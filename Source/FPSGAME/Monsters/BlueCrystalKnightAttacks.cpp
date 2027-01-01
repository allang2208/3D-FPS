#include "BlueCrystalKnightAttacks.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "MonsterCombatComponent.h"
#include "MonsterSpellAim.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/FPSIceSpikeVolley.h"
#include "../Skills/FPSIceWall.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Particles/ParticleSystem.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace BlueCrystalVolleyAssets
{
    const TCHAR* SpikeMeshes[3] = {
        TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_01.SM_IceSpike_01"),
        TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_02.SM_IceSpike_02"),
        TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_03.SM_IceSpike_03"),
    };
    const TCHAR* ShardMeshPath = TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard");
    const TCHAR* CrystalMatPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal.M_BlueCrystalKnight_Crystal");
    const TCHAR* ImpactParticlePath = TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact");
    const TCHAR* ImpactSoundPath = TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact");
    const TCHAR* CastSoundPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/S_Anna_CrystalVolleyCast.S_Anna_CrystalVolleyCast");
    const TCHAR* CastAttenPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/ATT_Anna_CrystalSpell_3D.ATT_Anna_CrystalSpell_3D");
}

ABlueCrystalVolleyAttack::ABlueCrystalVolleyAttack()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(false);
    SetNetCullDistanceSquared(FMath::Square(6500.f));

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(Root);
}

void ABlueCrystalVolleyAttack::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ABlueCrystalVolleyAttack, Caster);
    DOREPLIFETIME(ABlueCrystalVolleyAttack, TargetActor);
    DOREPLIFETIME(ABlueCrystalVolleyAttack, CrystalCount);
    DOREPLIFETIME(ABlueCrystalVolleyAttack, GatherDuration);
    DOREPLIFETIME(ABlueCrystalVolleyAttack, FlightSpeed);
    DOREPLIFETIME(ABlueCrystalVolleyAttack, bLaunched);
    DOREPLIFETIME(ABlueCrystalVolleyAttack, ReplicatedAimPoint);
}

void ABlueCrystalVolleyAttack::ConfigureAndStart(
    APawn* InCaster,
    AActor* InTarget,
    int32 InCrystalCount,
    float InDamagePerCrystal,
    float InGatherSeconds,
    float InFlightSpeed)
{
    Caster = InCaster;
    CasterController = InCaster ? InCaster->GetController() : nullptr;
    TargetActor = InTarget;
    CrystalCount = FMath::Clamp(InCrystalCount, 3, 11);
    DamagePerCrystal = FMath::Max(1.f, InDamagePerCrystal);
    GatherDuration = FMath::Clamp(InGatherSeconds, 0.25f, 2.5f);
    FlightSpeed = FMath::Max(800.f, InFlightSpeed);

    Flights.SetNum(CrystalCount);
    for (int32 I = 0; I < CrystalCount; ++I)
    {
        Flights[I].NoiseSeed = 17.3f * float(I + 1);
        Flights[I].bAlive = true;
    }

    if (GetNetMode() != NM_DedicatedServer)
    {
        EnsureVisualMeshes();
    }
    UpdateHoverFormation(0.f);
    SetLifeSpan(6.0f);
    if (HasAuthority()) ForceNetUpdate();
}

void ABlueCrystalVolleyAttack::BeginPlay()
{
    Super::BeginPlay();
    if (Flights.IsEmpty())
    {
        Flights.SetNum(FMath::Clamp(CrystalCount, 3, 11));
        for (int32 I = 0; I < Flights.Num(); ++I)
        {
            Flights[I].NoiseSeed = 17.3f * float(I + 1);
            Flights[I].bAlive = true;
        }
    }
    if (GetNetMode() != NM_DedicatedServer)
    {
        EnsureVisualMeshes();
    }
    // Late-join safety: if bLaunched replicated before BeginPlay(), seed hover crown positions then launch flights cleanly!
    if (bLaunched && !HasAuthority())
    {
        Age = GatherDuration;
        UpdateHoverFormation(0.f);
        OnRep_Launched();
    }
}

void ABlueCrystalVolleyAttack::EnsureVisualMeshes()
{
    if (bClientVisualsBuilt || GetNetMode() == NM_DedicatedServer) return;
    bClientVisualsBuilt = true;

    SpikeMeshVariants.Reset();
    for (int32 V = 0; V < 3; ++V)
    {
        if (auto* M = LoadObject<UStaticMesh>(nullptr, BlueCrystalVolleyAssets::SpikeMeshes[V]))
            SpikeMeshVariants.Add(M);
    }
    ShardMeshAsset = LoadObject<UStaticMesh>(nullptr, BlueCrystalVolleyAssets::ShardMeshPath);
    CrystalMaterial = LoadObject<UMaterialInterface>(nullptr, BlueCrystalVolleyAssets::CrystalMatPath);
    ImpactParticles = LoadObject<UParticleSystem>(nullptr, BlueCrystalVolleyAssets::ImpactParticlePath);
    ImpactSound = LoadObject<USoundBase>(nullptr, BlueCrystalVolleyAssets::ImpactSoundPath);
    CastSound = LoadObject<USoundBase>(nullptr, BlueCrystalVolleyAssets::CastSoundPath);
    CastAttenuation = LoadObject<USoundAttenuation>(nullptr, BlueCrystalVolleyAssets::CastAttenPath);

    // Play user's mastered CrystalVolley cast SFX right at gather onset (swell 0..0.90s -> launch climax @ 0.92s!)
    if (!bCastSoundPlayed && !bLaunched && CastSound)
    {
        bCastSoundPlayed = true;
        const FVector CastOrigin = Caster.IsValid() ? (Caster->GetActorLocation() + FVector(0.f, 0.f, 230.f)) : GetActorLocation();
        UGameplayStatics::PlaySoundAtLocation(this, CastSound, CastOrigin, 1.05f, 1.0f, 0.f, CastAttenuation);
    }

    const int32 Count = FMath::Clamp(CrystalCount, 3, 11);
    CrystalMeshes.SetNum(Count);
    for (int32 I = 0; I < Count; ++I)
    {
        auto* Comp = NewObject<UStaticMeshComponent>(this);
        Comp->SetupAttachment(Root);
        Comp->SetMobility(EComponentMobility::Movable);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetCastShadow(false);
        Comp->SetVisibleInRayTracing(false);
        Comp->bAffectDistanceFieldLighting = false;
        Comp->bReceivesDecals = false;
        Comp->SetCullDistance(5500.f);
        Comp->SetCanEverAffectNavigation(false);
        if (!SpikeMeshVariants.IsEmpty())
            Comp->SetStaticMesh(SpikeMeshVariants[I % SpikeMeshVariants.Num()]);
        if (CrystalMaterial)
            Comp->SetMaterial(0, CrystalMaterial);
        Comp->SetWorldScale3D(FVector(0.01f));
        Comp->RegisterComponent();
        CrystalMeshes[I] = Comp;
    }
}

FVector ABlueCrystalVolleyAttack::ComputeTargetAimPoint() const
{
    if (const AActor* Tgt = TargetActor.Get())
    {
        FVector BasePt = Tgt->GetActorLocation();
        if (const auto* Char = Cast<ACharacter>(Tgt))
            BasePt.Z += 16.f;

        if (const APawn* C = Caster.Get())
        {
            const FVector VolleyOrigin = C->GetActorLocation() + FVector(0.f, 0.f, 280.f);
            if (const APawn* TgtPawn = Cast<APawn>(Tgt))
            {
                // Shared exact quadratic ballistic intercept + capsule wall clamp + 1.0x/0.5x/0.0x cover fallback!
                // Gravity = 140.f matches StepFlights() line 275 1:1.
                const FVector LedAim = MonsterSpellAim::LaunchAim(C, TgtPawn, VolleyOrigin, BasePt, FlightSpeed, 3000.f, 140.f);
                // During hover gather preview, smoothly track 70% of lead; at launch commit 100% exact intercept!
                return bLaunched ? LedAim : FMath::Lerp(BasePt, LedAim, 0.70f);
            }
            const float ApproxFlight = FMath::Clamp(FVector::Dist(VolleyOrigin, BasePt) / FMath::Max(400.f, FlightSpeed), 0.05f, 1.35f);
            const FVector Led = MonsterSpellAim::PredictTargetPosition(C, Tgt, ApproxFlight, 420.f, bLaunched ? 0.90f : 0.65f);
            return FVector(Led.X, Led.Y, BasePt.Z);
        }
        return BasePt;
    }
    if (const APawn* C = Caster.Get())
    {
        return C->GetActorLocation() + C->GetActorForwardVector() * 900.f + FVector(0.f, 0.f, 40.f);
    }
    return GetActorLocation() + GetActorForwardVector() * 900.f;
}

void ABlueCrystalVolleyAttack::UpdateHoverFormation(float DeltaSeconds)
{
    const APawn* C = Caster.Get();
    const FVector BaseOrigin = C ? C->GetActorLocation() : GetActorLocation();
    const FVector AimPt = bLaunched ? FVector(ReplicatedAimPoint) : ComputeTargetAimPoint();
    FVector Fwd = (AimPt - BaseOrigin).GetSafeNormal2D();
    if (Fwd.IsNearlyZero()) Fwd = C ? C->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector;
    const FVector Right = FVector::CrossProduct(FVector::UpVector, Fwd).GetSafeNormal();

    // Smooth materialization scale-in over the first 0.45s
    const float GrowRaw = FMath::Clamp(Age / FMath::Max(0.25f, GatherDuration * 0.65f), 0.f, 1.f);
    const float Grow = GrowRaw * GrowRaw * (3.f - 2.f * GrowRaw);
    const int32 Count = Flights.Num();

    for (int32 I = 0; I < Count; ++I)
    {
        // Dramatic royal overhead crown arc above Anna (scaled +25% to clear her 240 cm towering helm!)
        const float T = Count > 1 ? (float(I) / float(Count - 1)) * 2.f - 1.f : 0.f; // -1..+1
        const float ArcAngle = T * FMath::DegreesToRadians(68.f);
        const float Lateral = FMath::Sin(ArcAngle) * 172.f;
        const float ArcHeight = 256.f + FMath::Cos(ArcAngle) * 78.f;
        const float FwdOffset = 42.f - FMath::Abs(T) * 35.f;
        const float BobZ = FMath::Sin(Age * 5.2f + Flights[I].NoiseSeed) * 8.0f * Grow;
        const float BobX = FMath::Cos(Age * 3.8f + Flights[I].NoiseSeed) * 5.0f * Grow;

        const FVector HoverPos = BaseOrigin + Fwd * FwdOffset + Right * (Lateral + BobX) + FVector(0.f, 0.f, ArcHeight + BobZ);
        const FVector Dir = (AimPt - HoverPos).GetSafeNormal();
        Flights[I].Position = HoverPos;
        Flights[I].Direction = Dir.IsNearlyZero() ? Fwd : Dir;

        if (CrystalMeshes.IsValidIndex(I) && CrystalMeshes[I])
        {
            FRotator Rot = Flights[I].Direction.Rotation();
            Rot.Roll += float(I) * 67.f + Age * 95.f;
            CrystalMeshes[I]->SetWorldLocationAndRotation(HoverPos, Rot, false, nullptr, ETeleportType::TeleportPhysics);
            CrystalMeshes[I]->SetWorldScale3D(FVector(1.35f, 1.15f, 1.15f) * FMath::Max(0.02f, Grow));
        }
    }
}

void ABlueCrystalVolleyAttack::LaunchAllSimultaneously()
{
    if (bLaunched) return;
    bLaunched = true;
    const FVector AimPt = ComputeTargetAimPoint();
    ReplicatedAimPoint = AimPt;

    const FVector BaseOrigin = Caster.IsValid() ? Caster->GetActorLocation() : GetActorLocation();
    const FVector Fwd = (AimPt - BaseOrigin).GetSafeNormal2D();
    const FVector Right = FVector::CrossProduct(FVector::UpVector, Fwd.IsNearlyZero() ? FVector::ForwardVector : Fwd).GetSafeNormal();

    const int32 Count = Flights.Num();
    for (int32 I = 0; I < Count; ++I)
    {
        // Tight convergence on target with subtle fan spread so dodging requires sidestep/cover
        const float T = Count > 1 ? (float(I) / float(Count - 1)) * 2.f - 1.f : 0.f;
        const FVector SpreadAim = AimPt + Right * (T * 42.f) + FVector(0.f, 0.f, FMath::Cos(T * PI * 0.5f) * 14.f - 8.f);
        FVector Dir = (SpreadAim - Flights[I].Position).GetSafeNormal();
        if (Dir.IsNearlyZero()) Dir = Fwd.IsNearlyZero() ? FVector::ForwardVector : Fwd;
        Flights[I].Direction = Dir;
        Flights[I].Velocity = Dir * FlightSpeed;
        Flights[I].RemainingRange = 3000.f;
        Flights[I].bAlive = true;
    }

    if (HasAuthority()) ForceNetUpdate();
}

void ABlueCrystalVolleyAttack::OnRep_Launched()
{
    if (!bLaunched) return;
    if (GetNetMode() != NM_DedicatedServer)
    {
        EnsureVisualMeshes();
    }
    if (Flights.IsEmpty())
    {
        Flights.SetNum(FMath::Clamp(CrystalCount, 3, 11));
        for (int32 I = 0; I < Flights.Num(); ++I)
        {
            Flights[I].NoiseSeed = 17.3f * float(I + 1);
            Flights[I].bAlive = true;
        }
        Age = GatherDuration;
        UpdateHoverFormation(0.f);
    }
    const FVector AimPt(ReplicatedAimPoint);
    const FVector BaseOrigin = Caster.IsValid() ? Caster->GetActorLocation() : GetActorLocation();
    const FVector Fwd = (AimPt - BaseOrigin).GetSafeNormal2D();
    const FVector Right = FVector::CrossProduct(FVector::UpVector, Fwd.IsNearlyZero() ? FVector::ForwardVector : Fwd).GetSafeNormal();
    const int32 Count = Flights.Num();
    for (int32 I = 0; I < Count; ++I)
    {
        const float T = Count > 1 ? (float(I) / float(Count - 1)) * 2.f - 1.f : 0.f;
        const FVector SpreadAim = AimPt + Right * (T * 42.f) + FVector(0.f, 0.f, FMath::Cos(T * PI * 0.5f) * 14.f - 8.f);
        FVector Dir = (SpreadAim - Flights[I].Position).GetSafeNormal();
        if (Dir.IsNearlyZero()) Dir = Fwd.IsNearlyZero() ? FVector::ForwardVector : Fwd;
        Flights[I].Direction = Dir;
        Flights[I].Velocity = Dir * FlightSpeed;
        Flights[I].RemainingRange = 3000.f;
    }
}

void ABlueCrystalVolleyAttack::StepFlights(float DeltaSeconds)
{
    UWorld* World = GetWorld();
    if (!World) return;

    int32 AliveCount = 0;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(BlueCrystalVolleyTrace), false, this);
    if (Caster.IsValid()) Query.AddIgnoredActor(Caster.Get());

    for (int32 I = 0; I < Flights.Num(); ++I)
    {
        auto& F = Flights[I];
        if (!F.bAlive) continue;
        ++AliveCount;

        // Subtle gravity arc for crisp readable magic trajectory
        F.Velocity.Z -= 140.f * DeltaSeconds;
        const FVector Step = F.Velocity * DeltaSeconds;
        const float StepLen = Step.Size();
        const FVector NextPos = F.Position + Step;
        F.RemainingRange -= StepLen;

        FHitResult Hit;
        const bool bHit = World->SweepSingleByChannel(
            Hit, F.Position, NextPos, FQuat::Identity, ECC_Pawn,
            FCollisionShape::MakeSphere(12.f), Query);

        if (bHit)
        {
            AActor* HitActor = Hit.GetActor();
            const bool bCasterIsAlly = Caster.IsValid() && Caster->ActorHasTag(TEXT("Friendly"));
            const bool bHitIsFriendly = HitActor && (HitActor->ActorHasTag(TEXT("Friendly"))
                || (Cast<APawn>(HitActor) && Cast<APawn>(HitActor)->IsPlayerControlled()));
            const bool bHitIsHostileMonster = HitActor && HitActor->FindComponentByClass<UMonsterCombatComponent>() != nullptr
                && !HitActor->ActorHasTag(TEXT("Friendly"));
            // Hostile caster skips fellow hostile monsters; Ally caster skips players & friendly allies!
            const bool bSkipFriendlyFire = bCasterIsAlly
                ? (HitActor == Caster.Get() || bHitIsFriendly)
                : bHitIsHostileMonster;
            if (!bSkipFriendlyFire)
            {
                const FVector ImpactPt = Hit.ImpactPoint.IsNearlyZero() ? NextPos : Hit.ImpactPoint;
                const FVector ImpactNrm = Hit.ImpactNormal.IsNearlyZero() ? -F.Direction : Hit.ImpactNormal;
                if (HasAuthority())
                {
                    if (HitActor)
                    {
                        if (auto* Wall = Cast<AFPSIceWall>(HitActor))
                        {
                            UGameplayStatics::ApplyDamage(Wall, DamagePerCrystal * 1.4f, CasterController.Get(), Caster.Get(), UStatusMagicDamage::StaticClass());
                        }
                        else if (APawn* VictimPawn = Cast<APawn>(HitActor))
                        {
                            // UStatusMagicDamage already applies target's MagicVulnerabilityMultiplier() downstream!
                            UGameplayStatics::ApplyDamage(VictimPawn, DamagePerCrystal, CasterController.Get(), Caster.Get(), UStatusMagicDamage::StaticClass());
                        }
                    }
                    MulticastCrystalImpact(I, ImpactPt, ImpactNrm);
                }
                F.bAlive = false;
                if (CrystalMeshes.IsValidIndex(I) && CrystalMeshes[I])
                    CrystalMeshes[I]->SetVisibility(false, true);
                continue;
            }
        }

        F.Position = NextPos;
        if (!F.Velocity.IsNearlyZero()) F.Direction = F.Velocity.GetSafeNormal();
        if (CrystalMeshes.IsValidIndex(I) && CrystalMeshes[I])
        {
            FRotator Rot = F.Direction.Rotation();
            Rot.Roll += float(I) * 67.f + PostLaunchAge * 360.f;
            CrystalMeshes[I]->SetWorldLocationAndRotation(F.Position, Rot, false, nullptr, ETeleportType::TeleportPhysics);
        }

        if (F.RemainingRange <= 0.f)
        {
            F.bAlive = false;
            if (CrystalMeshes.IsValidIndex(I) && CrystalMeshes[I])
                CrystalMeshes[I]->SetVisibility(false, true);
        }
    }

    if (HasAuthority() && AliveCount == 0 && PostLaunchAge > 0.35f)
    {
        Destroy();
    }
}

void ABlueCrystalVolleyAttack::MulticastCrystalImpact_Implementation(int32 CrystalIndex, FVector_NetQuantize Pos, FVector_NetQuantizeNormal Normal)
{
    if (Flights.IsValidIndex(CrystalIndex))
    {
        Flights[CrystalIndex].bAlive = false;
    }
    if (CrystalMeshes.IsValidIndex(CrystalIndex) && CrystalMeshes[CrystalIndex])
    {
        CrystalMeshes[CrystalIndex]->SetVisibility(false, true);
    }
    if (GetNetMode() == NM_DedicatedServer) return;
    EmitCrystalImpactLocal(Pos, Normal);
}

void ABlueCrystalVolleyAttack::EmitCrystalImpactLocal(const FVector& Pos, const FVector& Normal)
{
    UWorld* World = GetWorld();
    if (!World || GetNetMode() == NM_DedicatedServer) return;

    if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
    {
        Fluid->EmitColdImpact(Pos, Normal);
    }
    if (ImpactParticles)
    {
        UGameplayStatics::SpawnEmitterAtLocation(World, ImpactParticles, Pos, Normal.Rotation(), FVector(0.95f), true, EPSCPoolMethod::AutoRelease);
    }
    if (ShardMeshAsset && CrystalMaterial)
    {
        if (auto* Frags = World->SpawnActor<AFPSIceSpikeFragments>(Pos, FRotator::ZeroRotator))
        {
            Frags->SetActorScale3D(FVector(0.90f));
            Frags->Setup(ShardMeshAsset, CrystalMaterial, Normal);
        }
    }
    if (ImpactSound)
    {
        ColdSteelSpatialAudio::PlayAtLocation(World, ImpactSound, Pos, EColdSteelAudioTier::SkillAndMagic, 0.72f, FMath::RandRange(0.92f, 1.12f));
    }
}

void ABlueCrystalVolleyAttack::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    Age += DeltaSeconds;

    if (!bLaunched)
    {
        UpdateHoverFormation(DeltaSeconds);
        if (HasAuthority() && Age >= GatherDuration)
        {
            LaunchAllSimultaneously();
        }
    }
    else
    {
        PostLaunchAge += DeltaSeconds;
        StepFlights(DeltaSeconds);
    }
}

// ── ABlueCrystalDeathShard (Client-only Unconstrained Rigid-Body Death Debris) ──
ABlueCrystalDeathShard::ABlueCrystalDeathShard()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    bReplicates = false;
    ChunkMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ChunkMesh"));
    SetRootComponent(ChunkMesh);
    ChunkMesh->SetMobility(EComponentMobility::Movable);
    ChunkMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    ChunkMesh->SetCollisionObjectType(ECC_PhysicsBody);
    ChunkMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
    ChunkMesh->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
    ChunkMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
    ChunkMesh->SetCanEverAffectNavigation(false);
    ChunkMesh->SetCastShadow(false);
    ChunkMesh->SetVisibleInRayTracing(false);
    ChunkMesh->bAffectDistanceFieldLighting = false;
    ChunkMesh->bReceivesDecals = false;
    ChunkMesh->SetCullDistance(4500.f);
    ChunkMesh->SetLinearDamping(0.05f);
    ChunkMesh->SetAngularDamping(0.08f);
}

void ABlueCrystalDeathShard::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!bHasPendingLaunch || !ChunkMesh)
    {
        SetActorTickEnabled(false);
        return;
    }
    if (FBodyInstance* BI = ChunkMesh->GetBodyInstance(); BI && BI->IsValidBodyInstance() && BI->IsInstanceSimulatingPhysics())
    {
        BI->bUseCCD = true;
        BI->ClearForces();
        BI->ClearTorques();
        BI->SetLinearVelocity(PendingLinearVel, false);
        BI->SetAngularVelocityInRadians(FMath::DegreesToRadians(PendingAngularVelDeg), false);
        bHasPendingLaunch = false;
        SetActorTickEnabled(false);
    }
}

void ABlueCrystalDeathShard::LaunchRigidChunk(
    UStaticMesh* MeshAsset,
    UMaterialInterface* CrystalMat,
    const FVector& WorldPos,
    const FRotator& WorldRot,
    const FVector& Scale3D,
    const FVector& LinearImpulse,
    const FVector& AngularVelDeg,
    float LifeSeconds)
{
    if (GetNetMode() == NM_DedicatedServer || !ChunkMesh || !MeshAsset)
    {
        Destroy();
        return;
    }
    PendingLinearVel = LinearImpulse;
    PendingAngularVelDeg = AngularVelDeg;
    bHasPendingLaunch = true;

    SetActorLocationAndRotation(WorldPos, WorldRot, false, nullptr, ETeleportType::TeleportPhysics);
    ChunkMesh->SetStaticMesh(MeshAsset);
    if (CrystalMat)
    {
        ChunkMesh->SetMaterial(0, CrystalMat);
    }
    static TWeakObjectPtr<UPhysicalMaterial> CachedRigidPM;
    if (!CachedRigidPM.IsValid())
    {
        CachedRigidPM = LoadObject<UPhysicalMaterial>(nullptr, TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Physics/PM_CrystalResearcher_RigidCrystal.PM_CrystalResearcher_RigidCrystal"));
    }
    if (UPhysicalMaterial* RigidPM = CachedRigidPM.Get())
    {
        ChunkMesh->SetPhysMaterialOverride(RigidPM);
    }
    ChunkMesh->SetWorldScale3D(Scale3D);
    ChunkMesh->SetSimulatePhysics(true);
    ChunkMesh->WakeAllRigidBodies();
    // Apply immediately if Chaos body is already live, AND keep 1-tick deferred guard in case async mesh compile recreates BodyInstance!
    if (FBodyInstance* BI = ChunkMesh->GetBodyInstance(); BI && BI->IsValidBodyInstance() && BI->IsInstanceSimulatingPhysics())
    {
        BI->bUseCCD = true;
        BI->SetLinearVelocity(LinearImpulse, false);
        BI->SetAngularVelocityInRadians(FMath::DegreesToRadians(AngularVelDeg), false);
    }
    SetActorTickEnabled(true);
    SetLifeSpan(FMath::Clamp(LifeSeconds, 4.f, 24.f));
}
