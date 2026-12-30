#include "SupportBeamBrute.h"
#include "MonsterMeleeFootwork.h"
#include "MonsterCharacterMovementComponent.h"
#include "BellowSacCameraShake.h"
#include "FatZombieAnimInstance.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterDamageBalance.h"
#include "MonsterTargeting.h"
#include "SecurityHatComponent.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/MagicOcclusion.h"
#include "../Weapons/FPSImpactFXSubsystem.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/RootMotionSource.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "PhysicsEngine/BodyInstance.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

// ============================================================================
// ASupportBeamDebrisBurst — Sculpted 3D Oak Splinters / Mine-Slate Chunks + Soft Dust Puffs
// ============================================================================
ASupportBeamDebrisBurst::ASupportBeamDebrisBurst()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = false;
    SetActorEnableCollision(false);

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(Root);

    Shards = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Shards"));
    Shards->SetupAttachment(Root);
    Shards->SetMobility(EComponentMobility::Movable);
    Shards->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Shards->SetGenerateOverlapEvents(false);
    Shards->SetCastShadow(false);
    Shards->bReceivesDecals = false;
    Shards->SetVisibleInRayTracing(false);
    Shards->bAffectDistanceFieldLighting = false;
    Shards->SetCanEverAffectNavigation(false);
    Shards->SetCullDistance(4500.f);

    DustPuffs = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DustPuffs"));
    DustPuffs->SetupAttachment(Root);
    DustPuffs->SetMobility(EComponentMobility::Movable);
    DustPuffs->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    DustPuffs->SetGenerateOverlapEvents(false);
    DustPuffs->SetCastShadow(false);
    DustPuffs->bReceivesDecals = false;
    DustPuffs->SetVisibleInRayTracing(false);
    DustPuffs->bAffectDistanceFieldLighting = false;
    DustPuffs->SetCanEverAffectNavigation(false);
    DustPuffs->SetCullDistance(4500.f);
    DustPuffs->NumCustomDataFloats = 1;
}

void ASupportBeamDebrisBurst::LaunchBurst(const FVector& Origin, const FVector& NormalDir, UMaterialInterface* InMat, int32 Count, float SpeedMin, float SpeedMax, float ShardScaleCm, float LifeSeconds, bool bIsStone, float KnownFloorWorldZ)
{
    if (GetNetMode() == NM_DedicatedServer || !Shards)
    {
        Destroy();
        return;
    }

    // Use real sculpted 3D meshes (SM_SupportBeam_RockChunk for stone, SM_SupportBeam_WoodSplinter for wood) — NEVER BasicShapes/Cube!
    const TCHAR* MeshPath = bIsStone
        ? TEXT("/Game/Monsters/SupportBeamBrute/VFX/SM_SupportBeam_RockChunk.SM_SupportBeam_RockChunk")
        : TEXT("/Game/Monsters/SupportBeamBrute/VFX/SM_SupportBeam_WoodSplinter.SM_SupportBeam_WoodSplinter");
    if (UStaticMesh* ShardMesh = LoadObject<UStaticMesh>(nullptr, MeshPath))
        Shards->SetStaticMesh(ShardMesh);

    UMaterialInterface* ChosenMat = InMat;
    if (bIsStone || !ChosenMat)
    {
        if (UMaterialInterface* RockMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_MineRock.M_SupportBeam_MineRock")))
            ChosenMat = bIsStone ? RockMat : (ChosenMat ? ChosenMat : RockMat);
    }
    if (ChosenMat) Shards->SetMaterial(0, ChosenMat);

    // Subtle soft dust puff burst (unconditionally overrides Plane's WorldGridMaterial with M_SupportBeam_SlamDust!)
    if (DustPuffs)
    {
        if (UStaticMesh* PlaneMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")))
            DustPuffs->SetStaticMesh(PlaneMesh);
        if (UMaterialInterface* DustMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamDust.M_SupportBeam_SlamDust")))
            DustPuffs->SetMaterial(0, DustMat);
    }

    SetActorLocationAndRotation(Origin, FRotator::ZeroRotator);

    // CRITICAL FIX: Query static world geometry ONLY via ObjectType(ECC_WorldStatic) + walkable normal check!
    // Previously LineTraceSingleByChannel(ECC_WorldStatic) hit the Player/Brute capsule & shield at chest height,
    // clamping FloorLocalZ near 0 and leaving wood splinters frozen floating in mid-air!
    const bool bHasKnownFloor = (KnownFloorWorldZ > -1e8f);
    FloorLocalZ = bHasKnownFloor ? ((KnownFloorWorldZ - Origin.Z) + 2.5f) : -125.f;
    if (UWorld* World = GetWorld())
    {
        FHitResult FloorHit;
        FCollisionQueryParams QParams(SCENE_QUERY_STAT(SupportBeamDebrisFloor), false, this);
        FCollisionObjectQueryParams StaticObjParams(ECollisionChannel::ECC_WorldStatic);
        const float ProbeTopZ = bHasKnownFloor ? FMath::Min(Origin.Z - 6.f, KnownFloorWorldZ + 45.f) : (Origin.Z + 10.f);
        const FVector TraceStart(Origin.X, Origin.Y, ProbeTopZ);
        const FVector TraceEnd(Origin.X, Origin.Y, ProbeTopZ - 280.f);
        if (World->LineTraceSingleByObjectType(FloorHit, TraceStart, TraceEnd, StaticObjParams, QParams)
            && FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z >= 0.55f)
        {
            FloorLocalZ = (FloorHit.ImpactPoint.Z - Origin.Z) + 2.5f;
        }
    }
    if (!bIsStone && bHasKnownFloor && Origin.Z > KnownFloorWorldZ + 22.f)
    {
        // Elevated beam/shield impacts must ALWAYS fall down to real ground level, never freeze at chest height!
        FloorLocalZ = FMath::Min(FloorLocalZ, (KnownFloorWorldZ - Origin.Z) + 3.5f);
    }

    Duration = FMath::Max(0.45f, LifeSeconds);
    Elapsed = 0.f;
    States.Reset();
    Shards->ClearInstances();

    const bool bElevatedWood = (!bIsStone && bHasKnownFloor && Origin.Z > KnownFloorWorldZ + 22.f);
    const FVector Dir = NormalDir.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    const bool bNearVerticalDir = FMath::Abs(Dir.Z) > 0.72f;
    const int32 N = FMath::Clamp(Count, 4, 32);
    States.Reserve(N);
    for (int32 I = 0; I < N; ++I)
    {
        FShardState S;
        S.Pos = FVector(FMath::FRandRange(-10.f, 10.f), FMath::FRandRange(-10.f, 10.f), FMath::FRandRange(-6.f, 10.f));
        if (bElevatedWood && bNearVerticalDir)
        {
            // Horizontal radial timber shatter at beam height (NEVER shoot +600 cm/s straight up into the camera/sky!)
            const float Ang = (2.f * PI * I / float(FMath::Max(1, N))) + FMath::FRandRange(-0.28f, 0.28f);
            const FVector Radial(FMath::Cos(Ang), FMath::Sin(Ang), FMath::FRandRange(-0.18f, 0.28f));
            S.Vel = Radial.GetSafeNormal() * FMath::FRandRange(SpeedMin, SpeedMax) + FVector(0.f, 0.f, FMath::FRandRange(20.f, 95.f));
        }
        else
        {
            const FVector Spread = FMath::VRandCone(Dir, FMath::DegreesToRadians(62.f));
            const float ExtraUp = bElevatedWood ? FMath::FRandRange(15.f, 95.f) : FMath::FRandRange(85.f, 225.f);
            S.Vel = Spread * FMath::FRandRange(SpeedMin, SpeedMax) + FVector(0.f, 0.f, ExtraUp);
            if (bElevatedWood)
                S.Vel.Z = FMath::Clamp(S.Vel.Z, -180.f, 155.f);
        }
        S.Rot = FRotator(FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f));
        S.AngVel = FRotator(FMath::FRandRange(-520.f, 520.f), FMath::FRandRange(-520.f, 520.f), FMath::FRandRange(-520.f, 520.f));
        if (bIsStone)
        {
            // SM_SupportBeam_RockChunk is ~18 cm diameter -> scale into crisp 4-11 cm mine gravel/slate chunks
            const float Base = FMath::Clamp(ShardScaleCm / 11.f, 0.22f, 0.95f) * FMath::FRandRange(0.55f, 1.15f);
            S.Scale = FVector(Base * FMath::FRandRange(0.82f, 1.24f), Base * FMath::FRandRange(0.80f, 1.20f), Base * FMath::FRandRange(0.68f, 1.12f));
        }
        else
        {
            // SM_SupportBeam_WoodSplinter is ~28 cm long tapered split shard -> scale into authentic 12-30 cm splinters!
            const float Base = FMath::Clamp(ShardScaleCm / 7.5f, 0.42f, 1.35f) * FMath::FRandRange(0.58f, 1.22f);
            S.Scale = FVector(Base * FMath::FRandRange(0.80f, 1.35f), Base * FMath::FRandRange(0.65f, 1.10f), Base * FMath::FRandRange(0.60f, 1.05f));
        }
        States.Add(S);
        Shards->AddInstance(FTransform(S.Rot, S.Pos, S.Scale), false);
    }

    // Add 5-8 soft billowing sawdust / crushed-mine-dust puffs around impact
    Puffs.Reset();
    if (DustPuffs)
    {
        DustPuffs->ClearInstances();
        const int32 PuffCount = FMath::Clamp(Count / 3 + 2, 4, 8);
        Puffs.Reserve(PuffCount);
        for (int32 I = 0; I < PuffCount; ++I)
        {
            FPuffState P;
            P.Dir = FMath::VRandCone(Dir, FMath::DegreesToRadians(72.f)).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
            P.StartOffset = P.Dir * FMath::FRandRange(4.f, 16.f) + FVector(0.f, 0.f, FMath::FRandRange(0.f, 10.f));
            P.Speed = FMath::FRandRange(75.f, 165.f);
            P.RiseSpeed = FMath::FRandRange(35.f, 88.f);
            P.SizeStart = FMath::FRandRange(24.f, 40.f) * FMath::Clamp(ShardScaleCm / 5.5f, 0.75f, 1.5f);
            P.SizeEnd = P.SizeStart * FMath::FRandRange(2.1f, 2.9f);
            P.Life = FMath::FRandRange(0.45f, 0.74f);
            P.Roll0 = FMath::FRandRange(-180.f, 180.f);
            P.RollVel = FMath::FRandRange(-42.f, 42.f);
            Puffs.Add(P);
            const int32 Idx = DustPuffs->AddInstance(FTransform(FRotator::ZeroRotator, P.StartOffset, FVector(0.01f)), false);
            DustPuffs->SetCustomDataValue(Idx, 0, 0.f, false);
        }
    }
    SetLifeSpan(Duration + 0.12f);
}

void ASupportBeamDebrisBurst::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    Elapsed += DeltaSeconds;
    if (Shards && !States.IsEmpty())
    {
        const float Alpha = FMath::Clamp(Elapsed / FMath::Max(0.1f, Duration), 0.f, 1.f);
        const float Shrink = (Alpha > 0.74f) ? FMath::Clamp(1.f - (Alpha - 0.74f) / 0.26f, 0.02f, 1.f) : 1.f;
        for (int32 I = 0; I < States.Num(); ++I)
        {
            FShardState& S = States[I];
            S.Vel.Z -= 1650.f * DeltaSeconds;
            S.Pos += S.Vel * DeltaSeconds;
            if (S.Pos.Z <= FloorLocalZ)
            {
                S.Pos.Z = FloorLocalZ;
                if (!S.bBounced && S.Vel.Z < -95.f)
                {
                    S.bBounced = true;
                    S.Vel.Z = FMath::Abs(S.Vel.Z) * 0.26f;
                    S.Vel.X *= 0.50f;
                    S.Vel.Y *= 0.50f;
                    S.AngVel *= 0.42f;
                }
                else
                {
                    S.Vel.Z = 0.f;
                    S.Vel.X *= FMath::Clamp(1.f - 7.5f * DeltaSeconds, 0.f, 1.f);
                    S.Vel.Y *= FMath::Clamp(1.f - 7.5f * DeltaSeconds, 0.f, 1.f);
                    S.AngVel *= FMath::Clamp(1.f - 9.0f * DeltaSeconds, 0.f, 1.f);
                    // Lie flat cleanly on the ground instead of standing upright on a tip
                    S.Rot.Pitch = FMath::FInterpTo(S.Rot.Pitch, 0.f, DeltaSeconds, 12.f);
                    S.Rot.Roll  = FMath::FInterpTo(S.Rot.Roll,  0.f, DeltaSeconds, 12.f);
                }
            }
            S.Rot += S.AngVel * DeltaSeconds;
            Shards->UpdateInstanceTransform(I, FTransform(S.Rot, S.Pos, S.Scale * Shrink), false, I == States.Num() - 1, true);
        }
    }

    if (DustPuffs && !Puffs.IsEmpty())
    {
        FVector ViewLoc = GetActorLocation() + FVector(280.f, -120.f, 130.f);
        if (const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
            if (PC->PlayerCameraManager) ViewLoc = PC->PlayerCameraManager->GetCameraLocation();

        constexpr float Drag = 3.2f;
        bool bAnyAlive = false;
        const FVector Origin = GetActorLocation();
        for (int32 I = 0; I < Puffs.Num(); ++I)
        {
            const FPuffState& P = Puffs[I];
            if (Elapsed >= P.Life)
            {
                DustPuffs->UpdateInstanceTransform(I, FTransform(FRotator::ZeroRotator, P.StartOffset, FVector(0.001f)), false, I == Puffs.Num() - 1, true);
                DustPuffs->SetCustomDataValue(I, 0, 0.f, I == Puffs.Num() - 1);
                continue;
            }
            bAnyAlive = true;
            const float U = Elapsed / P.Life;
            const float DragDisp = (1.f - FMath::Exp(-Drag * Elapsed)) / Drag;
            const FVector LocalPos = P.StartOffset + P.Dir * (P.Speed * DragDisp) + FVector(0.f, 0.f, P.RiseSpeed * DragDisp);
            const FVector ToCam = (ViewLoc - (Origin + LocalPos)).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
            const FQuat BaseQ = FRotationMatrix::MakeFromZ(ToCam).ToQuat();
            const FQuat SpinQ(ToCam, FMath::DegreesToRadians(P.Roll0 + P.RollVel * Elapsed));
            const float SizeCm = FMath::Lerp(P.SizeStart, P.SizeEnd, FMath::Pow(U, 0.65f));
            const float S = SizeCm / 100.f;
            const float Alpha = FMath::Clamp(Elapsed / 0.05f, 0.f, 1.f) * (1.f - FMath::SmoothStep(0.28f, 1.f, U)) * 0.68f;
            DustPuffs->UpdateInstanceTransform(I, FTransform(SpinQ * BaseQ, LocalPos, FVector(S, S, 1.f)), false, I == Puffs.Num() - 1, true);
            DustPuffs->SetCustomDataValue(I, 0, Alpha, I == Puffs.Num() - 1);
        }
        DustPuffs->SetVisibility(bAnyAlive);
    }
}

// ============================================================================
// ASupportBeamSlamVFX — Multi-Layer Realistic Phase-2 Ground-Slam VFX
// ============================================================================
ASupportBeamSlamVFX::ASupportBeamSlamVFX()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = false;
    SetActorEnableCollision(false);

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(Root);

    CrackDecal = CreateDefaultSubobject<UDecalComponent>(TEXT("CrackDecal"));
    CrackDecal->SetupAttachment(Root);
    CrackDecal->SetFadeScreenSize(0.001f);
    CrackDecal->SortOrder = 2;

    ShockwaveRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ShockwaveRing"));
    ShockwaveRing->SetupAttachment(Root);
    ShockwaveRing->SetMobility(EComponentMobility::Movable);
    ShockwaveRing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ShockwaveRing->SetGenerateOverlapEvents(false);
    ShockwaveRing->SetCastShadow(false);
    ShockwaveRing->bReceivesDecals = false;
    ShockwaveRing->SetVisibleInRayTracing(false);
    ShockwaveRing->bAffectDistanceFieldLighting = false;
    ShockwaveRing->SetCanEverAffectNavigation(false);
    ShockwaveRing->SetCullDistance(5000.f);

    RockChunks = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("RockChunks"));
    RockChunks->SetupAttachment(Root);
    RockChunks->SetMobility(EComponentMobility::Movable);
    RockChunks->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    RockChunks->SetGenerateOverlapEvents(false);
    RockChunks->SetCastShadow(false);
    RockChunks->bReceivesDecals = false;
    RockChunks->SetVisibleInRayTracing(false);
    RockChunks->bAffectDistanceFieldLighting = false;
    RockChunks->SetCanEverAffectNavigation(false);
    RockChunks->SetCullDistance(4500.f);

    DustPlumes = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DustPlumes"));
    DustPlumes->SetupAttachment(Root);
    DustPlumes->SetMobility(EComponentMobility::Movable);
    DustPlumes->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    DustPlumes->SetGenerateOverlapEvents(false);
    DustPlumes->SetCastShadow(false);
    DustPlumes->bReceivesDecals = false;
    DustPlumes->SetVisibleInRayTracing(false);
    DustPlumes->bAffectDistanceFieldLighting = false;
    DustPlumes->SetCanEverAffectNavigation(false);
    DustPlumes->SetCullDistance(5000.f);
    DustPlumes->NumCustomDataFloats = 1;
}

void ASupportBeamSlamVFX::LaunchSlam(const FVector& Origin, const FVector& SurfaceNormal, float RadiusCM, const FVector& OverrideCameraLoc)
{
    if (GetNetMode() == NM_DedicatedServer)
    {
        Destroy();
        return;
    }
    if (CrackDecal)
    {
        if (UMaterialInterface* CrackMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamCrack.M_SupportBeam_SlamCrack")))
            CrackDecal->SetDecalMaterial(CrackMat);
    }
    if (UStaticMesh* PlaneMesh = ((ShockwaveRing && !ShockwaveRing->GetStaticMesh()) || (DustPlumes && !DustPlumes->GetStaticMesh()))
        ? LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")) : nullptr)
    {
        if (ShockwaveRing && !ShockwaveRing->GetStaticMesh()) ShockwaveRing->SetStaticMesh(PlaneMesh);
        if (DustPlumes && !DustPlumes->GetStaticMesh()) DustPlumes->SetStaticMesh(PlaneMesh);
    }
    // CRITICAL V10 FIX: /Engine/BasicShapes/Plane ships with WorldGridMaterial (white checkerboard mosaic!) in slot 0,
    // so checking !GetMaterial(0) ALWAYS failed and left ShockwaveRing & DustPlumes rendering WorldGridMaterial!
    // Assign our custom SM6 VFX materials UNCONDITIONALLY!
    if (ShockwaveRing)
    {
        if (UMaterialInterface* WaveMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamWave.M_SupportBeam_SlamWave")))
            ShockwaveRing->SetMaterial(0, WaveMat);
    }
    if (RockChunks && !RockChunks->GetStaticMesh())
    {
        if (UStaticMesh* RockMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/VFX/SM_SupportBeam_RockChunk.SM_SupportBeam_RockChunk")))
            RockChunks->SetStaticMesh(RockMesh);
    }
    if (RockChunks)
    {
        if (UMaterialInterface* RockMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_MineRock.M_SupportBeam_MineRock")))
            RockChunks->SetMaterial(0, RockMat);
    }
    if (DustPlumes)
    {
        if (UMaterialInterface* DustMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamDust.M_SupportBeam_SlamDust")))
            DustPlumes->SetMaterial(0, DustMat);
    }
    ImpactNormal = SurfaceNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    BlastRadiusCM = FMath::Clamp(RadiusCM, 90.f, 600.f);
    CachedAuditCamera = OverrideCameraLoc;
    Elapsed = 0.f;
    bLaunched = true;

    SetActorLocationAndRotation(Origin, FRotator::ZeroRotator);

    // 1) Shattered radiating stone crater decal flush onto ground plane (tight 22 cm depth avoids projecting up characters' legs)
    const float RScale = FMath::Clamp(BlastRadiusCM / 165.f, 0.85f, 2.35f);
    if (CrackDecal)
    {
        const float DecalR = FMath::Min(BlastRadiusCM * 0.92f, 340.f);
        CrackDecal->DecalSize = FVector(22.f, DecalR, DecalR);
        FRotator DecalRot = FRotationMatrix::MakeFromX(-ImpactNormal).Rotator();
        DecalRot.Roll = FMath::FRandRange(-180.f, 180.f);
        CrackDecal->SetWorldLocationAndRotation(Origin + ImpactNormal * 2.f, DecalRot);
        CrackDecal->MarkRenderStateDirty();
        CrackMID = CrackDecal->CreateDynamicMaterialInstance();
    }

    // 2) Expanding radial shockwave dust ring
    if (ShockwaveRing)
    {
        const FRotator RingRot = FRotationMatrix::MakeFromZ(ImpactNormal).Rotator();
        ShockwaveRing->SetWorldLocationAndRotation(Origin + ImpactNormal * 4.5f, RingRot);
        WaveMID = ShockwaveRing->CreateDynamicMaterialInstance(0);
    }

    // 3) Angular fractured mine-slate rock chunks scaled proportionally with BlastRadiusCM (28 on 165cm slam, 38 on 5m charge AOE!)
    Rocks.Reset();
    RockChunks->ClearInstances();
    const FVector TangentA = (FMath::Abs(ImpactNormal.Z) < 0.9f)
        ? FVector::CrossProduct(ImpactNormal, FVector::UpVector).GetSafeNormal()
        : FVector::ForwardVector;
    const FVector TangentB = FVector::CrossProduct(ImpactNormal, TangentA).GetSafeNormal();

    const int32 RockCount = (BlastRadiusCM >= 300.f) ? 38 : 28;
    const float RockReach = FMath::Lerp(1.f, RScale, 0.72f);
    Rocks.Reserve(RockCount);
    for (int32 I = 0; I < RockCount; ++I)
    {
        const float Ang = (2.f * PI * I / float(RockCount)) + FMath::FRandRange(-0.18f, 0.18f);
        const FVector Radial = TangentA * FMath::Cos(Ang) + TangentB * FMath::Sin(Ang);
        const bool bHeavyBoulder = (I % 3 == 0);
        FRockState R;
        const float StartR = FMath::FRandRange(10.f, 44.f) * RockReach;
        R.StartOffset = Radial * StartR + ImpactNormal * FMath::FRandRange(4.f, 14.f);
        const float OutSpd = (bHeavyBoulder ? FMath::FRandRange(180.f, 360.f) : FMath::FRandRange(260.f, 540.f)) * RockReach;
        const float UpSpd  = (bHeavyBoulder ? FMath::FRandRange(220.f, 380.f) : FMath::FRandRange(250.f, 460.f)) * FMath::Lerp(1.f, RScale, 0.30f);
        R.Vel0 = Radial * OutSpd + ImpactNormal * UpSpd;
        R.Rot0 = FRotator(FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f));
        R.AngVel = FRotator(FMath::FRandRange(-420.f, 420.f), FMath::FRandRange(-420.f, 420.f), FMath::FRandRange(-420.f, 420.f));
        const float Base = (bHeavyBoulder ? FMath::FRandRange(0.75f, 1.32f) : FMath::FRandRange(0.35f, 0.76f)) * FMath::Lerp(1.f, RScale, 0.28f);
        R.Scale = FVector(Base * FMath::FRandRange(0.85f, 1.25f), Base * FMath::FRandRange(0.80f, 1.20f), Base * FMath::FRandRange(0.70f, 1.15f));
        R.GroundLocalZ = 5.5f * Base;
        Rocks.Add(R);
        RockChunks->AddInstance(FTransform(R.Rot0, R.StartOffset, R.Scale), false);
    }

    // 4) Billowing volumetric stone-ash dust plumes scaled to BlastRadiusCM so 5m Charge AOE fills the shockwave wake seamlessly!
    Dusts.Reset();
    DustPlumes->ClearInstances();
    const int32 RingPlumes = (BlastRadiusCM >= 300.f) ? 24 : 16;
    const int32 CrownPlumes = 8;
    const int32 DustCount = RingPlumes + CrownPlumes;
    const float DustReach = FMath::Lerp(1.f, RScale, 0.95f);
    const float DustSizeMul = FMath::Lerp(1.f, RScale, 0.42f);
    Dusts.Reserve(DustCount);
    for (int32 I = 0; I < DustCount; ++I)
    {
        FDustState D;
        if (I < RingPlumes)
        {
            const float Ang = (2.f * PI * I / float(RingPlumes)) + FMath::FRandRange(-0.15f, 0.15f);
            D.Dir = (TangentA * FMath::Cos(Ang) + TangentB * FMath::Sin(Ang)).GetSafeNormal();
            const bool bOuterWave = (BlastRadiusCM >= 300.f) && ((I % 2) == 1);
            const float StartDist = bOuterWave ? FMath::FRandRange(70.f, 155.f) : FMath::FRandRange(24.f, 64.f);
            D.StartOffset = D.Dir * (StartDist * FMath::Lerp(1.f, RScale, 0.65f)) + ImpactNormal * FMath::FRandRange(14.f, 30.f);
            D.Speed = (bOuterWave ? FMath::FRandRange(340.f, 520.f) : FMath::FRandRange(220.f, 390.f)) * DustReach;
            D.RiseSpeed = FMath::FRandRange(65.f, 130.f) * FMath::Lerp(1.f, RScale, 0.25f);
            D.SizeStart = FMath::FRandRange(64.f, 94.f) * DustSizeMul;
            D.SizeEnd = FMath::FRandRange(155.f, 235.f) * DustSizeMul;
            D.Life = FMath::FRandRange(0.95f, 1.35f);
            D.Delay = bOuterWave ? FMath::FRandRange(0.02f, 0.07f) : FMath::FRandRange(0.0f, 0.04f);
        }
        else
        {
            // Rising central dust crown billowing around and above the impact!
            const float Ang = 2.f * PI * (I - RingPlumes) / float(CrownPlumes) + 0.35f;
            D.Dir = (TangentA * FMath::Cos(Ang) + TangentB * FMath::Sin(Ang)).GetSafeNormal();
            D.StartOffset = D.Dir * (FMath::FRandRange(10.f, 34.f) * FMath::Lerp(1.f, RScale, 0.45f)) + ImpactNormal * FMath::FRandRange(18.f, 38.f);
            D.Speed = FMath::FRandRange(55.f, 140.f) * FMath::Lerp(1.f, RScale, 0.55f);
            D.RiseSpeed = FMath::FRandRange(145.f, 235.f) * FMath::Lerp(1.f, RScale, 0.28f);
            D.SizeStart = FMath::FRandRange(70.f, 102.f) * DustSizeMul;
            D.SizeEnd = FMath::FRandRange(180.f, 255.f) * DustSizeMul;
            D.Life = FMath::FRandRange(1.05f, 1.45f);
            D.Delay = 0.01f;
        }
        D.Roll0 = FMath::FRandRange(-180.f, 180.f);
        D.RollVel = FMath::FRandRange(-36.f, 36.f);
        Dusts.Add(D);
        const int32 Idx = DustPlumes->AddInstance(FTransform(FRotator::ZeroRotator, D.StartOffset, FVector(0.01f)), false);
        DustPlumes->SetCustomDataValue(Idx, 0, 0.f, false);
    }

    FVector InitView = CachedAuditCamera;
    if (InitView.IsNearlyZero())
    {
        if (const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
            if (PC->PlayerCameraManager) InitView = PC->PlayerCameraManager->GetCameraLocation();
    }
    if (InitView.IsNearlyZero()) InitView = Origin + FVector(300.f, -150.f, 140.f);
    UpdateVisuals(0.016f, InitView);
    SetLifeSpan(3.8f);
}

void ASupportBeamSlamVFX::EvaluateAtAgeForAudit(float AgeSeconds, const FVector& CameraLoc)
{
    if (!bLaunched) return;
    Elapsed = FMath::Max(0.f, AgeSeconds);
    CachedAuditCamera = CameraLoc;
    UpdateVisuals(Elapsed, CameraLoc);
}

void ASupportBeamSlamVFX::UpdateVisuals(float AgeSeconds, const FVector& ViewLoc)
{
    const FVector Origin = GetActorLocation();

    // 1) Crater crack decal fade (holds crisp 2.2s, fades smoothly over 1.3s)
    if (CrackMID)
    {
        const float Fade = (AgeSeconds < 2.2f)
            ? FMath::Clamp(AgeSeconds / 0.05f, 0.25f, 1.f)
            : FMath::Clamp(1.f - (AgeSeconds - 2.2f) / 1.3f, 0.f, 1.f);
        CrackMID->SetScalarParameterValue(TEXT("FadeAlpha"), Fade * 0.96f);
    }

    // 2) Expanding radial shockwave dust ring (matches BlastRadiusCM closely so dust billows ride right behind the wave front!)
    if (ShockwaveRing && WaveMID)
    {
        const float WaveDur = (BlastRadiusCM >= 300.f) ? 0.56f : 0.44f;
        if (AgeSeconds <= WaveDur)
        {
            const float U = FMath::Clamp(AgeSeconds / WaveDur, 0.f, 1.f);
            const float EaseOut = 1.f - FMath::Pow(1.f - U, 2.35f);
            const float MaxWaveR = (BlastRadiusCM >= 300.f) ? (BlastRadiusCM * 1.06f) : (BlastRadiusCM * 1.24f);
            const float CurR = FMath::Lerp(28.f, MaxWaveR, EaseOut);
            const float S = (CurR * 2.f) / 100.f; // Plane is 100x100 cm
            ShockwaveRing->SetVisibility(true);
            ShockwaveRing->SetWorldScale3D(FVector(S, S, 1.f));
            const float Alpha = (1.f - FMath::SmoothStep(0.16f, 1.f, U)) * 0.78f;
            WaveMID->SetScalarParameterValue(TEXT("WaveAlpha"), Alpha);
            WaveMID->SetScalarParameterValue(TEXT("GlowScale"), FMath::Lerp(0.95f, 0.48f, U));
        }
        else
        {
            ShockwaveRing->SetVisibility(false);
        }
    }

    // 3) Analytic 1-bounce mine-rock trajectories (exact at any timestamp AgeSeconds!)
    if (RockChunks && !Rocks.IsEmpty())
    {
        constexpr float G = 1120.f;
        constexpr float RockDur = 1.55f;
        const float Shrink = (AgeSeconds > 1.15f) ? FMath::Clamp(1.f - (AgeSeconds - 1.15f) / (RockDur - 1.15f), 0.f, 1.f) : 1.f;
        const bool bRocksAlive = (AgeSeconds < RockDur);
        RockChunks->SetVisibility(bRocksAlive);
        if (bRocksAlive)
        {
            for (int32 I = 0; I < Rocks.Num(); ++I)
            {
                const FRockState& R = Rocks[I];
                const float Vz0 = FVector::DotProduct(R.Vel0, ImpactNormal);
                const float Z0  = FVector::DotProduct(R.StartOffset, ImpactNormal);
                const float Disc = Vz0 * Vz0 + 2.f * G * FMath::Max(0.f, Z0 - R.GroundLocalZ);
                const float TImpact = (Vz0 + FMath::Sqrt(FMath::Max(0.f, Disc))) / G;

                FVector LocalPos;
                FRotator LocalRot;
                if (AgeSeconds <= TImpact)
                {
                    LocalPos = R.StartOffset + R.Vel0 * AgeSeconds - ImpactNormal * (0.5f * G * AgeSeconds * AgeSeconds);
                    LocalRot = R.Rot0 + R.AngVel * AgeSeconds;
                }
                else
                {
                    // Single crisp floor bounce + ground skitter!
                    const FVector HitPos = R.StartOffset + R.Vel0 * TImpact - ImpactNormal * (0.5f * G * TImpact * TImpact);
                    const FVector VHit = R.Vel0 - ImpactNormal * (G * TImpact);
                    const float VnHit = FVector::DotProduct(VHit, ImpactNormal);
                    const FVector VtHit = VHit - ImpactNormal * VnHit;
                    const FVector VBounce = VtHit * 0.56f + ImpactNormal * (FMath::Abs(VnHit) * 0.34f);
                    const float Tb = AgeSeconds - TImpact;
                    const float Vbn = FVector::DotProduct(VBounce, ImpactNormal);
                    const float TSettle = FMath::Max(0.05f, (2.f * Vbn) / G);
                    const float TUse = FMath::Min(Tb, TSettle);
                    LocalPos = HitPos + VBounce * TUse - ImpactNormal * (0.5f * G * TUse * TUse);
                    if (Tb > TSettle)
                    {
                        // Gentle skitter stop along ground after settling
                        const float Ts = FMath::Min(Tb - TSettle, 0.25f);
                        LocalPos += (VtHit * 0.18f) * Ts * (1.f - 0.5f * Ts / 0.25f);
                    }
                    LocalRot = R.Rot0 + R.AngVel * (TImpact + TUse * 0.45f);
                }
                RockChunks->UpdateInstanceTransform(I, FTransform(LocalRot, LocalPos, R.Scale * Shrink), false, I == Rocks.Num() - 1, true);
            }
        }
    }

    // 4) 18 camera-facing volumetric billowing mine-dust clouds (PerInstanceCustomData[0] per-puff fade!)
    if (DustPlumes && !Dusts.IsEmpty())
    {
        constexpr float Drag = 2.75f;
        bool bAnyAlive = false;
        for (int32 I = 0; I < Dusts.Num(); ++I)
        {
            const FDustState& D = Dusts[I];
            const float T = AgeSeconds - D.Delay;
            if (T <= 0.f || T >= D.Life)
            {
                DustPlumes->UpdateInstanceTransform(I, FTransform(FRotator::ZeroRotator, D.StartOffset, FVector(0.001f)), false, false, true);
                DustPlumes->SetCustomDataValue(I, 0, 0.f, I == Dusts.Num() - 1);
                continue;
            }
            bAnyAlive = true;
            const float U = T / D.Life;
            // Integrated exponential air drag: x(t) = v0 * (1 - exp(-k*t)) / k
            const float DragDisp = (1.f - FMath::Exp(-Drag * T)) / Drag;
            const FVector LocalPos = D.StartOffset + D.Dir * (D.Speed * DragDisp) + ImpactNormal * (D.RiseSpeed * DragDisp);
            const FVector WorldPos = Origin + LocalPos;
            const FVector ToCam = (ViewLoc - WorldPos).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
            // Plane normal is +Z -> align +Z toward camera with gentle roll swirl!
            const FQuat BaseBillboard = FRotationMatrix::MakeFromZ(ToCam).ToQuat();
            const FQuat SpinQ(ToCam, FMath::DegreesToRadians(D.Roll0 + D.RollVel * T));
            const float SizeCm = FMath::Lerp(D.SizeStart, D.SizeEnd, FMath::Pow(U, 0.65f));
            const float S = SizeCm / 100.f;
            const float Alpha = FMath::Clamp(T / 0.07f, 0.f, 1.f) * (1.f - FMath::SmoothStep(0.32f, 1.f, U));
            DustPlumes->UpdateInstanceTransform(I, FTransform(SpinQ * BaseBillboard, LocalPos, FVector(S, S, 1.f)), false, I == Dusts.Num() - 1, true);
            DustPlumes->SetCustomDataValue(I, 0, Alpha, I == Dusts.Num() - 1);
        }
        DustPlumes->SetVisibility(bAnyAlive);
    }
}

void ASupportBeamSlamVFX::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!bLaunched) return;
    Elapsed += DeltaSeconds;
    FVector ViewLoc = CachedAuditCamera;
    if (ViewLoc.IsNearlyZero())
    {
        if (const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
            if (PC->PlayerCameraManager) ViewLoc = PC->PlayerCameraManager->GetCameraLocation();
    }
    if (ViewLoc.IsNearlyZero()) ViewLoc = GetActorLocation() + FVector(300.f, -150.f, 140.f);
    UpdateVisuals(Elapsed, ViewLoc);
}

// ============================================================================
// ASupportBeamBrute — Lv6 Elite Dual-Phase Mine Support-Beam Brute
// ============================================================================
ASupportBeamBrute::ASupportBeamBrute(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
    // 218 cm hulking Elite miner brute (42x109 -> shares existing BlindSupplicantM07 50x312 NavMesh!)
    GetCapsuleComponent()->InitCapsuleSize(42.f, 109.f);
    BareSkullCapsuleRadius = 40.f;
    BareSkullCapsuleHalfHeight = 105.f;
    Tags.Remove(TEXT("MinerZombie"));
    Tags.Add(TEXT("SupportBeamBrute"));

    // Legacy-to-UE5 Lv6 Elite core contract (V9: doubled HP 900 -> 1800, scaled beam guard durability 420 -> 840 @ 50% frontal DR)
    Level = 6;
    Rank = EMonsterRank::Elite;
    MaxHealth = Health = 1800.f;
    MaxBeamDurability = BeamDurability = 840.f;
    BeamShieldReductionRatio = 0.50f;
    ChargeAoeRadiusCM = 500.f;
    ChargeStunSeconds = 1.5f;
    BaseAttackPower = 52.f;
    AggroRadius = 2200.f;
    LeashRadius = 4400.f;
    CorpseSeconds = 20.f;
    DeathRagdollFraction = 0.56f;
    RagdollImpulseSpeed = 165.f;
    ExperienceReward = 420;
    bHelmetBlocksFirstHeadshot = true;
    GetCharacterMovement()->RotationRate = FRotator(0.f, 420.f, 0.f);
    ArcPathing.ArcStrength = 0.14f;
    AnimationBlendSeconds = 0.22f;
    if (Combat) Combat->DizzyPlayRate = 0.95f;

    MinerHeadMaterial = nullptr;
    MinerHandMaterial = nullptr;
    EmergeClip = nullptr;
    AttackSound = nullptr;

    if (GetMesh()) GetMesh()->SetReceivesDecals(false);
    if (MinerHelmet) MinerHelmet->SetReceivesDecals(false);
    if (PrimaryWeaponMesh)
    {
        PrimaryWeaponMesh->SetVisibility(true);
        PrimaryWeaponMesh->SetHiddenInGame(false);
    }

    // Two splintered broken beam halves (hidden during Phase 1, swapped in on BeamBreak snap, then physically flung!)
    BrokenBeamLeftMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BrokenBeamLeftMesh"));
    BrokenBeamLeftMesh->SetupAttachment(GetMesh());
    BrokenBeamLeftMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BrokenBeamLeftMesh->SetGenerateOverlapEvents(false);
    BrokenBeamLeftMesh->SetCanEverAffectNavigation(false);
    BrokenBeamLeftMesh->bReceivesDecals = false;
    BrokenBeamLeftMesh->SetVisibleInRayTracing(false);
    BrokenBeamLeftMesh->bAffectDistanceFieldLighting = false;
    BrokenBeamLeftMesh->SetCullDistance(5000.f);
    BrokenBeamLeftMesh->SetVisibility(false);
    BrokenBeamLeftMesh->SetHiddenInGame(true);

    BrokenBeamRightMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BrokenBeamRightMesh"));
    BrokenBeamRightMesh->SetupAttachment(GetMesh());
    BrokenBeamRightMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BrokenBeamRightMesh->SetGenerateOverlapEvents(false);
    BrokenBeamRightMesh->SetCanEverAffectNavigation(false);
    BrokenBeamRightMesh->bReceivesDecals = false;
    BrokenBeamRightMesh->SetVisibleInRayTracing(false);
    BrokenBeamRightMesh->bAffectDistanceFieldLighting = false;
    BrokenBeamRightMesh->SetCullDistance(5000.f);
    BrokenBeamRightMesh->SetVisibility(false);
    BrokenBeamRightMesh->SetHiddenInGame(true);

    // Deep, restrained mine-family hulk audio (inherits S_MineZombie_Idle bone-creak at low hulking pitch, spaced footsteps)
    IdleVoiceVolume = 0.44f;
    IdleVoicePitchMin = 0.85f;
    IdleVoicePitchMax = 0.91f;
    IdleVoiceFalloffCM = 920.f;
    ChaseSoundCooldown = 10.0f;
    ChaseSoundVolume = 0.36f;
    ChaseSoundPitchMin = 0.72f;
    ChaseSoundPitchMax = 0.78f;
    StepStrideDistanceCM = 108.f;
    MinStepIntervalSeconds = 0.56f;
    StepSoundVolume = 0.58f;
    StepPitchMin = 0.94f;
    StepPitchMax = 1.06f;
    StepFalloffDistanceCM = 1150.f;
    if (BodyVoice)
    {
        BodyVoice->VolumeMultiplier = IdleVoiceVolume;
        BodyVoice->AttenuationOverrides.AttenuationShapeExtents = FVector(140.f, 0.f, 0.f);
        BodyVoice->AttenuationOverrides.FalloffDistance = IdleVoiceFalloffCM;
    }
    if (StepVoice) StepVoice->AttenuationOverrides.FalloffDistance = StepFalloffDistanceCM;

    ApplyPhaseProfile(ESupportBeamPhase::Armed);
    ConfigureEquipmentLights();
}

void ASupportBeamBrute::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Meshes/SK_SupportBeamBrute.SK_SupportBeamBrute")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Props/SM_SupportBeamBrute_Helmet.SM_SupportBeamBrute_Helmet")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_ArmedIdle.A_SupportBeamBrute_ArmedIdle")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_ArmedWalk.A_SupportBeamBrute_ArmedWalk")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_BeamThrust.A_SupportBeamBrute_BeamThrust")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_BeamSweep.A_SupportBeamBrute_BeamSweep")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_ArmedCharge.A_SupportBeamBrute_ArmedCharge")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_BeamBreak.A_SupportBeamBrute_BeamBreak")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_UnarmedIdle.A_SupportBeamBrute_UnarmedIdle")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_UnarmedWalk.A_SupportBeamBrute_UnarmedWalk")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_UnarmedSlam.A_SupportBeamBrute_UnarmedSlam")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_UnarmedCharge.A_SupportBeamBrute_UnarmedCharge")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_ArmedHit.A_SupportBeamBrute_ArmedHit")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_ArmedStagger.A_SupportBeamBrute_ArmedStagger")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_Hit.A_SupportBeamBrute_Hit")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_Stagger.A_SupportBeamBrute_Stagger")));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_Death.A_SupportBeamBrute_Death")));
    if (bIncludeVisuals)
    {
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Materials/M_SupportBeamBrute_Body.M_SupportBeamBrute_Body")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Materials/M_SupportBeam_FreshWood.M_SupportBeam_FreshWood")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Materials/M_SupportBeam_Timber.M_SupportBeam_Timber")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Props/SM_SupportBeam_Intact.SM_SupportBeam_Intact")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Props/SM_SupportBeam_HalfL.SM_SupportBeam_HalfL")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Props/SM_SupportBeam_HalfR.SM_SupportBeam_HalfR")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/VFX/SM_SupportBeam_RockChunk.SM_SupportBeam_RockChunk")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/VFX/SM_SupportBeam_WoodSplinter.SM_SupportBeam_WoodSplinter")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_MineRock.M_SupportBeam_MineRock")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamCrack.M_SupportBeam_SlamCrack")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamWave.M_SupportBeam_SlamWave")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamDust.M_SupportBeam_SlamDust")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_GuardHit.S_SupportBeam_GuardHit")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Break.S_SupportBeam_Break")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Sweep.S_SupportBeam_Sweep")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_FistSlam.S_SupportBeam_FistSlam")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_ChargeRoar.S_SupportBeam_ChargeRoar")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_ChargeImpact.S_SupportBeam_ChargeImpact")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Step01.S_SupportBeam_Step01")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Step02.S_SupportBeam_Step02")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Step03.S_SupportBeam_Step03")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Step04.S_SupportBeam_Step04")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/SC_SupportBeam_HeavyStep.SC_SupportBeam_HeavyStep")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Death.S_SupportBeam_Death")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/NiagaraExamples/FX_Weapons/Impacts/NS_Impact_Concrete.NS_Impact_Concrete")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_MineZombie_Idle.S_MineZombie_Idle")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/FreeGameSoundsVol1/SFX/Pickaxe_Strike_Metal_Vein/Pickaxe_Strike_Metal_Vein_01.Pickaxe_Strike_Metal_Vein_01")));
    }
}

void ASupportBeamBrute::EnsureAssetsLoaded()
{
    if (bMinerAssetsLoaded || HasAnyFlags(RF_ClassDefaultObject)) return;
    bMinerAssetsLoaded = true;

    EnsureCommonMinerAudioAndAI();

    if (!VisualMesh)
        VisualMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Meshes/SK_SupportBeamBrute.SK_SupportBeamBrute"));
    if (MinerHelmet && !MinerHelmet->GetStaticMesh())
    {
        if (UStaticMesh* HelmetAsset = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Props/SM_SupportBeamBrute_Helmet.SM_SupportBeamBrute_Helmet")))
            MinerHelmet->SetStaticMesh(HelmetAsset);
    }

    if (!ArmedIdleClip) ArmedIdleClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_ArmedIdle.A_SupportBeamBrute_ArmedIdle"));
    if (!ArmedWalkClip) ArmedWalkClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_ArmedWalk.A_SupportBeamBrute_ArmedWalk"));
    if (!BeamThrustClip) BeamThrustClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_BeamThrust.A_SupportBeamBrute_BeamThrust"));
    if (!BeamSweepClip) BeamSweepClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_BeamSweep.A_SupportBeamBrute_BeamSweep"));
    if (!ArmedChargeClip) ArmedChargeClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_ArmedCharge.A_SupportBeamBrute_ArmedCharge"));
    if (!BeamBreakClip) BeamBreakClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_BeamBreak.A_SupportBeamBrute_BeamBreak"));
    if (!UnarmedIdleClip) UnarmedIdleClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_UnarmedIdle.A_SupportBeamBrute_UnarmedIdle"));
    if (!UnarmedWalkClip) UnarmedWalkClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_UnarmedWalk.A_SupportBeamBrute_UnarmedWalk"));
    if (!UnarmedSlamClip) UnarmedSlamClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_UnarmedSlam.A_SupportBeamBrute_UnarmedSlam"));
    if (!UnarmedChargeClip) UnarmedChargeClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_UnarmedCharge.A_SupportBeamBrute_UnarmedCharge"));
    if (!ArmedHitClip) ArmedHitClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_ArmedHit.A_SupportBeamBrute_ArmedHit"));
    if (!ArmedStaggerClip) ArmedStaggerClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_ArmedStagger.A_SupportBeamBrute_ArmedStagger"));
    if (!UnarmedHitClip) UnarmedHitClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_Hit.A_SupportBeamBrute_Hit"));
    if (!UnarmedStaggerClip) UnarmedStaggerClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_Stagger.A_SupportBeamBrute_Stagger"));
    if (!DeathClip)
    {
        DeathClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_Death.A_SupportBeamBrute_Death"));
        DeathVariants.Reset();
        if (DeathClip) DeathVariants.Add(DeathClip);
    }

    if (GetNetMode() != NM_DedicatedServer)
    {
        if (!BruteBodyMaterial)
        {
            BruteBodyMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Materials/M_SupportBeamBrute_Body.M_SupportBeamBrute_Body"));
            MinerBodyMaterial = BruteBodyMaterial;
        }
        if (!SplinterWoodMaterial)
            SplinterWoodMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Materials/M_SupportBeam_FreshWood.M_SupportBeam_FreshWood"));
        if (!TimberWoodMaterial)
            TimberWoodMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Materials/M_SupportBeam_Timber.M_SupportBeam_Timber"));
        if (!MineRockMaterial)
            MineRockMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_MineRock.M_SupportBeam_MineRock"));
        if (PrimaryWeaponMesh && !PrimaryWeaponMesh->GetStaticMesh())
        {
            if (UStaticMesh* IntactBeamAsset = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Props/SM_SupportBeam_Intact.SM_SupportBeam_Intact")))
                PrimaryWeaponMesh->SetStaticMesh(IntactBeamAsset);
        }
        if (BrokenBeamLeftMesh && !BrokenBeamLeftMesh->GetStaticMesh())
        {
            if (UStaticMesh* HalfLAsset = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Props/SM_SupportBeam_HalfL.SM_SupportBeam_HalfL")))
                BrokenBeamLeftMesh->SetStaticMesh(HalfLAsset);
        }
        if (BrokenBeamRightMesh && !BrokenBeamRightMesh->GetStaticMesh())
        {
            if (UStaticMesh* HalfRAsset = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Props/SM_SupportBeam_HalfR.SM_SupportBeam_HalfR")))
                BrokenBeamRightMesh->SetStaticMesh(HalfRAsset);
        }
        if (!BeamGuardHitSound) BeamGuardHitSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_GuardHit.S_SupportBeam_GuardHit"));
        if (!BeamBreakSound) BeamBreakSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Break.S_SupportBeam_Break"));
        if (!BeamSweepSound) BeamSweepSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Sweep.S_SupportBeam_Sweep"));
        // BeamThrust intentionally reuses BeamSweepSound across melee & charge launch (saves unused SoundWave residency).
        if (!BeamThrustSound) BeamThrustSound = BeamSweepSound;
        if (!FistSlamSound) FistSlamSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_FistSlam.S_SupportBeam_FistSlam"));
        if (!ChargeRoarSound) ChargeRoarSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_ChargeRoar.S_SupportBeam_ChargeRoar"));
        if (!ChargeAoeImpactSound) ChargeAoeImpactSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_ChargeImpact.S_SupportBeam_ChargeImpact"));
        if (!HeavyStepCue) HeavyStepCue = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Audio/SC_SupportBeam_HeavyStep.SC_SupportBeam_HeavyStep"));
        if (!BruteDeathSound) BruteDeathSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_Death.S_SupportBeam_Death"));
        if (HeavyStepCue)
        {
            StepSoundA = HeavyStepCue;
            StepSoundB = HeavyStepCue;
        }
        if (BruteDeathSound)
            NurseDeathSound = BruteDeathSound;
        if (!SlamConcreteNiagara) SlamConcreteNiagara = LoadObject<UNiagaraSystem>(nullptr, TEXT("/Game/NiagaraExamples/FX_Weapons/Impacts/NS_Impact_Concrete.NS_Impact_Concrete"));
    }

    ApplyPhaseProfile(BeamPhase);
    AlignVisual();
    AttachEquipment();
}

void ASupportBeamBrute::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ASupportBeamBrute, BeamPhase);
    DOREPLIFETIME(ASupportBeamBrute, BeamDurability);
    DOREPLIFETIME(ASupportBeamBrute, BeamBreakStartServerTime);
    DOREPLIFETIME(ASupportBeamBrute, ChargeState);
    DOREPLIFETIME(ASupportBeamBrute, ChargeStateStartServerTime);
    DOREPLIFETIME(ASupportBeamBrute, bChargeUsesBeam);
    DOREPLIFETIME(ASupportBeamBrute, ActiveArmedAttackStyle);
    DOREPLIFETIME(ASupportBeamBrute, ArmedAttackSerial);
}

void ASupportBeamBrute::AlignVisual()
{
    Super::AlignVisual();
    if (GetMesh())
    {
        // SK_SupportBeamBrute is authored facing exact +Y_ue (-Y_blender): lock yaw to exact -90 deg
        // so walking, thrusting & helmet align 0.00 deg dead-straight with Actor +X (fixes 7.91 deg foot-yaw skew)!
        GetMesh()->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
        if (BruteBodyMaterial) GetMesh()->SetMaterial(0, BruteBodyMaterial);
    }
}

void ASupportBeamBrute::ConfigureEquipmentLights()
{
    Super::ConfigureEquipmentLights();
    // Crushed dark-steel Brute helmet has STRICTLY NO headlamp!
    if (!HeadlampLight) return;
    HeadlampLight->SetIntensity(0.f);
    HeadlampLight->SetVisibility(false);
    HeadlampLight->SetHiddenInGame(true);
    HeadlampLight->SetComponentTickEnabled(false);
}

void ASupportBeamBrute::AttachEquipment()
{
    if (!VisualMesh) return;
    // Exact authored +Y_ue mesh forward (matches locked -90 deg mesh yaw -> dead-straight +X_actor!)
    const FVector Forward(0.f, 1.f, 0.f);
    const FVector Up = FVector::UpVector;

    // 1) Seat crushed lampless dark-steel helmet cleanly over the 218 cm Brute's forward-leaning skull crown!
    //    Use head_end (CrownT) XY+Z so helmet tracks the exact cranium center regardless of neck pivot offset.
    FTransform HeadT, CrownT;
    if (MinerHelmet && GetMeshRefBoneTransform(VisualMesh, TEXT("Head"), HeadT))
    {
        const bool bHasCrown = GetMeshRefBoneTransform(VisualMesh, TEXT("head_end"), CrownT);
        const FVector CrownLoc = bHasCrown
            ? CrownT.GetLocation()
            : (HeadT.GetLocation() + Forward * 15.f + FVector(0.f, 0.f, 31.f));
        const FVector HelmetPos(CrownLoc.X, CrownLoc.Y, CrownLoc.Z - 14.7f);
        // Align elongated helmet front/back axis along character Forward with slight -6 deg brow tilt
        const FQuat HelmetRot = FRotationMatrix::MakeFromXZ(Forward, Up).ToQuat() * FRotator(-6.f, 0.f, 0.f).Quaternion();
        FTransform HelmetLocal = FTransform(HelmetRot, HelmetPos).GetRelativeTransform(HeadT);
        HelmetLocal.SetScale3D(FVector(0.93f));
        MinerHelmet->HeadBone = TEXT("Head");
        MinerHelmet->HeadAttachmentTransform = HelmetLocal;
        if (!MinerHelmet->IsDropped())
        {
            if (MinerHelmet->GetAttachParent() != GetMesh() || MinerHelmet->GetAttachSocketName() != TEXT("Head"))
                MinerHelmet->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("Head"));
            MinerHelmet->SetRelativeTransform(HelmetLocal);
        }
        MinerHelmet->SyncHelmetCollision();
    }

    // 2) Exact V5 palm-pocket attachment for Intact Beam + HalfL/HalfR (matches Blender V5 +11.5cm HandY / +9.8cm PalmIn 1:1!)
    //    UE 5.8 FBX import negates Blender Y -> -Y: HalfL FreshWood lies on +Y_ue and HalfR FreshWood lies on -Y_ue.
    //    Aligning local +Y along -BeamAxis (Left -> Right) and local +X along +HandY (Forward) seats BOTH fractured
    //    tips facing INWARD with 0 deg roll jump relative to UpdateTwoHandBeamTransform(), and +/-8 cm outward shift
    //    meets flush at the exact snap center!
    auto BindHandProp = [this](UStaticMeshComponent* Comp, FName HandBone, FName MidBone, FName IndexBone, FName PinkyBone, bool bIsLeft, float ShaftShiftCm)
    {
        FTransform HandT, MidT, IdxT, PnkT;
        if (!Comp || !GetMeshRefBoneTransform(VisualMesh, HandBone, HandT)) return;
        const FVector HandY = GetMeshRefBoneTransform(VisualMesh, MidBone, MidT)
            ? (MidT.GetLocation() - HandT.GetLocation()).GetSafeNormal()
            : FVector(0.f, 0.f, -1.f);
        FVector BeamAxis;
        if (GetMeshRefBoneTransform(VisualMesh, IndexBone, IdxT) && GetMeshRefBoneTransform(VisualMesh, PinkyBone, PnkT))
        {
            const FVector Raw = bIsLeft ? (PnkT.GetLocation() - IdxT.GetLocation()) : (IdxT.GetLocation() - PnkT.GetLocation());
            BeamAxis = (Raw - HandY * FVector::DotProduct(Raw, HandY)).GetSafeNormal();
        }
        else
        {
            BeamAxis = -FVector::CrossProduct(FVector::UpVector, GetMeshRefForward2D(VisualMesh)).GetSafeNormal();
        }
        const FVector PalmIn = FVector::CrossProduct(HandY, BeamAxis).GetSafeNormal();
        const FVector GripPos = HandT.GetLocation() + HandY * 11.5f + PalmIn * 9.8f + BeamAxis * ShaftShiftCm;
        const FQuat GripRot = FRotationMatrix::MakeFromXY(HandY, -BeamAxis).ToQuat();
        const FTransform LocalT = FTransform(GripRot, GripPos).GetRelativeTransform(HandT);
        if (Comp->GetAttachParent() != GetMesh() || Comp->GetAttachSocketName() != HandBone)
            Comp->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, HandBone);
        Comp->SetRelativeTransform(LocalT);
    };

    if (!bPrimaryWeaponDropped)
        BindHandProp(PrimaryWeaponMesh, TEXT("RightHand"), TEXT("RightHandMiddle1"), TEXT("RightHandIndex1"), TEXT("RightHandPinky1"), false, 40.f);
    if (!bHalvesFlung)
    {
        BindHandProp(BrokenBeamLeftMesh,  TEXT("LeftHand"),  TEXT("LeftHandMiddle1"),  TEXT("LeftHandIndex1"),  TEXT("LeftHandPinky1"),  true,  +8.f);
        BindHandProp(BrokenBeamRightMesh, TEXT("RightHand"), TEXT("RightHandMiddle1"), TEXT("RightHandIndex1"), TEXT("RightHandPinky1"), false, -8.f);
    }
}

void ASupportBeamBrute::ApplyPhaseProfile(ESupportBeamPhase Phase)
{
    IdleVariants.Reset();
    WalkVariants.Reset();
    AttackVariants.Reset();
    HitVariants.Reset();
    StaggerVariants.Reset();

    if (Phase == ESupportBeamPhase::Unarmed)
    {
        // Exact +50% move speed boost after breaking the beam (165 -> 247.5 cm/s); UnarmedWalkClip authored @ 225 cm/s -> 1.10x brisk stride!
        UnarmedWalkSpeedCM = ArmedWalkSpeedCM * EnragedMoveSpeedMultiplier;
        WalkSpeed = UnarmedWalkSpeedCM;
        AnimationWalkSpeed = 225.f;
        // Exact +25% attack power boost after breaking the beam (52 -> 65 base ATK; 75 -> 94 melee slam!)
        AttackDamage = FMath::RoundToFloat(BaseAttackPower * EnragedAttackPowerMultiplier * 1.45f);
        AttackRange = UnarmedSlamReachCM / MonsterCombatTuning::AttackDistanceScale;
        MeleeReachGraceCM = 35.f;
        RecoveryTime = 0.80f;
        ContactTime = 0.72f;
        ContactEnd = 0.88f;
        SwingSoundTime = 0.60f;
        SwingAttackSound = nullptr; // Phase-2 FistSlamSound plays ONCE at exact ContactTime via MulticastFistSlamFX!
        MeleeKnockbackSpeed = 440.f;
        MeleeKnockbackLift = 145.f;

        if (UnarmedIdleClip) { IdleClip = UnarmedIdleClip; IdleVariants.Add(UnarmedIdleClip); }
        if (UnarmedWalkClip) { WalkClip = UnarmedWalkClip; WalkVariants.Add(UnarmedWalkClip); }
        if (UnarmedSlamClip) { AttackClip = UnarmedSlamClip; AttackVariants.Add(UnarmedSlamClip); }
        if (UnarmedHitClip) { HitReactionClip = UnarmedHitClip; HitVariants.Add(UnarmedHitClip); }
        if (UnarmedStaggerClip) { StaggerClip = UnarmedStaggerClip; StaggerVariants.Add(UnarmedStaggerClip); }
    }
    else
    {
        const float Rate = FMath::Clamp(ArmedAttackPlayRate, 0.5f, 2.5f);
        WalkSpeed = ArmedWalkSpeedCM;
        AnimationWalkSpeed = ArmedWalkSpeedCM;
        AttackDamage = FMath::RoundToFloat(BaseAttackPower * 1.45f); // 75
        AttackRange = BeamThrustReachCM / MonsterCombatTuning::AttackDistanceScale;
        MeleeReachGraceCM = 35.f;
        RecoveryTime = 1.05f;
        ContactTime = 0.68f / Rate;
        ContactEnd = 0.88f / Rate;
        SwingSoundTime = 0.50f / Rate;
        SwingAttackSound = BeamSweepSound ? BeamSweepSound : BeamThrustSound;
        MeleeKnockbackSpeed = 720.f;
        MeleeKnockbackLift = 185.f;

        if (ArmedIdleClip) { IdleClip = ArmedIdleClip; IdleVariants.Add(ArmedIdleClip); }
        if (ArmedWalkClip) { WalkClip = ArmedWalkClip; WalkVariants.Add(ArmedWalkClip); }
        if (BeamThrustClip) { AttackClip = BeamThrustClip; AttackVariants.Add(BeamThrustClip); }
        if (BeamSweepClip) { AttackVariants.Add(BeamSweepClip); }
        UAnimSequence* UseHit = ArmedHitClip ? ArmedHitClip.Get() : UnarmedHitClip.Get();
        UAnimSequence* UseStag = ArmedStaggerClip ? ArmedStaggerClip.Get() : UnarmedStaggerClip.Get();
        if (UseHit) { HitReactionClip = UseHit; HitVariants.Add(UseHit); }
        if (UseStag) { StaggerClip = UseStag; StaggerVariants.Add(UseStag); }
    }

    if (Combat)
    {
        if (HitReactionClip) Combat->HitClip = HitReactionClip;
        if (StaggerClip) Combat->DizzyClip = StaggerClip;
    }

    if (UCharacterMovementComponent* Move = GetCharacterMovement())
        Move->MaxWalkSpeed = WalkSpeed;
}

void ASupportBeamBrute::BeginPlay()
{
    EnsureAssetsLoaded();
    BeamDurability = FMath::Clamp(BeamDurability, 0.f, MaxBeamDurability);
    ApplyPhaseProfile(BeamPhase);
    Super::BeginPlay();

    // Ensure headlamp remains strictly disabled (Super::BeginPlay may toggle based on helmet)
    ConfigureEquipmentLights();

    // Create dynamic body material instance for live crimson red eye glow (smoldering -> enraged -> charge surge -> off on death)
    if (GetNetMode() != NM_DedicatedServer && GetMesh() && BruteBodyMaterial)
    {
        BodyMID = GetMesh()->CreateDynamicMaterialInstance(0, BruteBodyMaterial);
        CurrentEyeGlow = (BeamPhase == ESupportBeamPhase::Unarmed) ? EyeGlowEnragedIntensity : EyeGlowArmedIntensity;
        UpdateEyeGlow(0.f);
    }

    // Late-joiner state sync
    if (!HasAuthority())
    {
        OnRep_BeamPhase();
        if (ChargeState != ESupportBeamChargeState::None)
            OnRep_ChargeState();
    }
}

void ASupportBeamBrute::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    StopChargeMotion();
    Super::EndPlay(EndPlayReason);
}

void ASupportBeamBrute::UpdateTwoHandBeamTransform()
{
    const bool bHoldingIntact = (BeamPhase == ESupportBeamPhase::Armed) || (BeamPhase == ESupportBeamPhase::Breaking && !bHalvesSwapped);
    if (!PrimaryWeaponMesh || !GetMesh() || bPrimaryWeaponDropped || !bHoldingIntact)
        return;
    if (!PrimaryWeaponMesh->IsVisible() || PrimaryWeaponMesh->bHiddenInGame)
        return;

    const FVector WR = GetMesh()->GetSocketLocation(TEXT("RightHand"));
    const FVector WL = GetMesh()->GetSocketLocation(TEXT("LeftHand"));
    const FVector MR = GetMesh()->GetSocketLocation(TEXT("RightHandMiddle1"));
    const FVector ML = GetMesh()->GetSocketLocation(TEXT("LeftHandMiddle1"));
    const FVector IR = GetMesh()->GetSocketLocation(TEXT("RightHandIndex1"));
    const FVector PR = GetMesh()->GetSocketLocation(TEXT("RightHandPinky1"));
    const FVector IL = GetMesh()->GetSocketLocation(TEXT("LeftHandIndex1"));
    const FVector PL = GetMesh()->GetSocketLocation(TEXT("LeftHandPinky1"));

    // Exact V3 coordinate-invariant dual-palm pocket center (+11.5 cm wrist->knuckle, +9.8 cm palm->timber axis)!
    const FVector HandYR = (MR - WR).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
    const FVector HandYL = (ML - WL).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
    const FVector PalmInR = FVector::CrossProduct(HandYR, (IR - PR).GetSafeNormal(UE_SMALL_NUMBER, -GetActorRightVector())).GetSafeNormal();
    const FVector PalmInL = FVector::CrossProduct(HandYL, (PL - IL).GetSafeNormal(UE_SMALL_NUMBER, -GetActorRightVector())).GetSafeNormal();

    const FVector RightPalm = WR + HandYR * 11.5f + PalmInR * 9.8f;
    const FVector LeftPalm  = WL + HandYL * 11.5f + PalmInL * 9.8f;
    const FVector Span = LeftPalm - RightPalm;
    const float Dist = Span.Size();
    if (Dist < 18.f || Dist > 155.f) return;

    // Align SM_SupportBeam_Intact's +Y_ue (rusted iron band end!) toward LeftPalm so the iron band stays on
    // the EXACT SAME LEFT SIDE across the t=0.56s snap into SM_SupportBeam_HalfL (iron band on outer Left)!
    const FVector BeamY = Span / Dist;
    const FQuat WorldQ = FRotationMatrix::MakeFromYZ(BeamY, FVector::UpVector).ToQuat();
    const FVector MidPoint = (RightPalm + LeftPalm) * 0.5f;
    PrimaryWeaponMesh->SetWorldLocationAndRotation(MidPoint, WorldQ, false, nullptr, ETeleportType::TeleportPhysics);
}

void ASupportBeamBrute::UpdateEyeGlow(float DeltaSeconds)
{
    if (!BodyMID) return;
    const float Now = GetWorld() ? float(GetWorld()->GetTimeSeconds()) : 0.f;
    float TargetIntensity = EyeGlowArmedIntensity;
    // Ultra-low G/B keeps HDR emissive pure blood-crimson red under UE5 ACES Filmic (never shifts orange/yellow!)
    FLinearColor TargetColor(1.0f, 0.004f, 0.002f, 1.f);

    if (State == ENurseState::Dead)
    {
        TargetIntensity = 0.f;
    }
    else if (ChargeState == ESupportBeamChargeState::Windup || ChargeState == ESupportBeamChargeState::Rush)
    {
        TargetIntensity = EyeGlowChargeIntensity + 1.8f * FMath::Sin(Now * 14.f);
        TargetColor = FLinearColor(1.0f, 0.008f, 0.003f, 1.f);
    }
    else if (BeamPhase == ESupportBeamPhase::Breaking)
    {
        const float Ramp = FMath::Clamp(BeamBreakElapsed / FMath::Max(0.2f, BeamSnapTimeSeconds), 0.f, 1.f);
        TargetIntensity = FMath::Lerp(EyeGlowArmedIntensity, EyeGlowEnragedIntensity + 3.f, Ramp);
        TargetColor = FLinearColor(1.0f, FMath::Lerp(0.004f, 0.007f, Ramp), 0.002f, 1.f);
    }
    else if (BeamPhase == ESupportBeamPhase::Unarmed)
    {
        TargetIntensity = EyeGlowEnragedIntensity + 1.2f * FMath::Sin(Now * 5.2f);
        TargetColor = FLinearColor(1.0f, 0.006f, 0.002f, 1.f);
    }
    else
    {
        TargetIntensity = EyeGlowArmedIntensity + 0.6f * FMath::Sin(Now * 3.1f);
    }

    CurrentEyeGlow = (DeltaSeconds > 0.f)
        ? FMath::FInterpTo(CurrentEyeGlow, TargetIntensity, DeltaSeconds, (State == ENurseState::Dead) ? 3.5f : 9.f)
        : TargetIntensity;
    BodyMID->SetScalarParameterValue(TEXT("EyeGlowIntensity"), CurrentEyeGlow);
    BodyMID->SetVectorParameterValue(TEXT("EyeGlowColor"), TargetColor);
}

void ASupportBeamBrute::UpdateEquipmentVisuals(float DeltaSeconds)
{
    // Never turn on HeadlampLight (lampless steel helmet!)
    if (HeadlampLight && HeadlampLight->IsVisible())
        HeadlampLight->SetVisibility(false);

    UpdateEyeGlow(DeltaSeconds);

    const bool bHoldingIntact = (BeamPhase == ESupportBeamPhase::Armed) || (BeamPhase == ESupportBeamPhase::Breaking && !bHalvesSwapped);
    if (bHoldingIntact && State != ENurseState::Dead && !bPrimaryWeaponDropped)
        UpdateTwoHandBeamTransform();
}

void ASupportBeamBrute::Tick(float DeltaSeconds)
{
    const ENurseState StateBeforeTick = State;
    Super::Tick(DeltaSeconds);

    // Eliminate dead-frame freeze when Attack ends -> Recovery (immediately crossfade into breathing Idle!)
    if (State == ENurseState::Recovery && StateBeforeTick == ENurseState::Attack &&
        !IsBeamBreaking() && !IsCharging() && GetNetMode() != NM_DedicatedServer && IdleClip)
    {
        if (auto* Animation = GetBlendedAnimation())
            Animation->TransitionTo(IdleClip, true, false, 0.20f);
    }

    if (HasAuthority() && ChargeCooldownRemaining > 0.f)
        ChargeCooldownRemaining = FMath::Max(0.f, ChargeCooldownRemaining - DeltaSeconds);

    if (ChargeState != ESupportBeamChargeState::None)
    {
        if (State == ENurseState::Dead || State == ENurseState::Stagger || IsBeamBreaking())
        {
            if (HasAuthority()) CancelCharge();
        }
        else
        {
            TickCharge(DeltaSeconds);
        }
    }

    // Drive 2.60 s V6 Over-the-Knee BeamBreak phase transition (snap at 0.62s -> whip-fling halves at 1.54s -> Phase 2 at 2.60s!)
    if (BeamPhase == ESupportBeamPhase::Breaking && State != ENurseState::Dead)
    {
        const double SyncedNow = CurrentSyncedServerTime();
        BeamBreakElapsed = (BeamBreakStartServerTime > 0.f && SyncedNow >= BeamBreakStartServerTime)
            ? float(SyncedNow - BeamBreakStartServerTime)
            : (BeamBreakElapsed + DeltaSeconds);

        if (UCharacterMovementComponent* Move = GetCharacterMovement())
            Move->StopMovementImmediately();

        if (GetNetMode() != NM_DedicatedServer && BeamBreakClip)
        {
            if (auto* Animation = GetBlendedAnimation())
                Animation->SetCombatTime(FMath::Clamp(BeamBreakElapsed, 0.f, BeamBreakClip->GetPlayLength()));
        }

        // Start 3-stage timber-break SFX 0.36s before visual snap (0.26s) so tension creak builds into the exact 0.62s split!
        if (GetNetMode() != NM_DedicatedServer && !bBreakSoundTriggered && BeamBreakSound
            && BeamBreakElapsed >= FMath::Max(0.f, BeamSnapTimeSeconds - 0.36f)
            && BeamBreakElapsed < BeamSnapTimeSeconds + 0.25f)
        {
            bBreakSoundTriggered = true;
            const FVector BreakLoc = PrimaryWeaponMesh ? PrimaryWeaponMesh->GetComponentLocation() : (GetActorLocation() + GetActorForwardVector() * 48.f + FVector(0.f, 0.f, 118.f));
            UGameplayStatics::PlaySoundAtLocation(
                this, BeamBreakSound, BreakLoc,
                1.22f, FMath::FRandRange(0.96f, 1.04f), 0.f, GetCachedSoundAttenuation(2400.f));
        }

        if (!bHalvesSwapped && BeamBreakElapsed >= BeamSnapTimeSeconds)
            SwapBeamToBrokenHalves(HasAuthority());

        if (!bHalvesFlung && BeamBreakElapsed >= BeamFlingTimeSeconds)
            FlingBrokenHalvesWithPhysics();

        if (GetNetMode() != NM_DedicatedServer && !bHalvesSwapped)
            UpdateEquipmentVisuals(DeltaSeconds);

        if (HasAuthority() && BeamBreakElapsed >= BeamBreakDurationSeconds)
            EnterPhase2Unarmed();
    }

    PrevBruteState = State;
}

void ASupportBeamBrute::BeginBeamBreakTransition()
{
    if (!HasAuthority() || BeamPhase != ESupportBeamPhase::Armed || State == ENurseState::Dead)
        return;

    // Interrupt active armed charge or attack & stop locomotion cleanly
    if (ChargeState != ESupportBeamChargeState::None)
        CancelCharge();
    if (State == ENurseState::Attack)
        CancelAttackForLocomotion();
    if (UCharacterMovementComponent* Move = GetCharacterMovement())
        Move->StopMovementImmediately();

    BeamDurability = 0.f;
    BeamPhase = ESupportBeamPhase::Breaking;
    BeamBreakStartServerTime = float(CurrentSyncedServerTime());
    BeamBreakElapsed = 0.f;
    bHalvesSwapped = false;
    bHalvesFlung = false;
    bBreakSoundTriggered = false;

    if (GetNetMode() != NM_DedicatedServer && BeamBreakClip)
    {
        if (auto* Animation = GetBlendedAnimation())
        {
            Animation->TransitionTo(BeamBreakClip, false, true, 0.12f);
            Animation->SetCombatTime(0.f);
        }
    }
    ForceNetUpdate();
}

void ASupportBeamBrute::SwapBeamToBrokenHalves(bool bPlayFX)
{
    if (bHalvesSwapped) return;
    bHalvesSwapped = true;

    const FVector SnapLoc = PrimaryWeaponMesh ? PrimaryWeaponMesh->GetComponentLocation() : (GetActorLocation() + GetActorForwardVector() * 48.f + FVector(0.f, 0.f, 118.f));

    if (PrimaryWeaponMesh)
    {
        PrimaryWeaponMesh->SetVisibility(false);
        PrimaryWeaponMesh->SetHiddenInGame(true);
        PrimaryWeaponMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }

    if (GetNetMode() != NM_DedicatedServer)
    {
        if (BrokenBeamLeftMesh && !bHalvesFlung)
        {
            BrokenBeamLeftMesh->SetVisibility(true);
            BrokenBeamLeftMesh->SetHiddenInGame(false);
        }
        if (BrokenBeamRightMesh && !bHalvesFlung)
        {
            BrokenBeamRightMesh->SetVisibility(true);
            BrokenBeamRightMesh->SetHiddenInGame(false);
        }
    }

    if (bPlayFX && HasAuthority())
        MulticastBeamBreakSnap(SnapLoc);
}

void ASupportBeamBrute::FlingSingleHalf(UStaticMeshComponent* HalfMesh, FName HandBone, float OutwardSign)
{
    if (!HalfMesh || !HalfMesh->GetStaticMesh()) return;
    if (GetNetMode() == NM_DedicatedServer)
    {
        HalfMesh->SetVisibility(false);
        HalfMesh->SetHiddenInGame(true);
        HalfMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        return;
    }

    HalfMesh->SetVisibility(true);
    HalfMesh->SetHiddenInGame(false);
    ReleaseMeshPropWithPhysics(HalfMesh, HandBone, 6.8f);

    // High-power outward & forward fling matching V2 violent whip-fling of A_SupportBeamBrute_BeamBreak!
    const FVector RightDir = GetActorRightVector().GetSafeNormal2D();
    const FVector FwdDir = GetActorForwardVector().GetSafeNormal2D();
    const FVector FlingVel = RightDir * (OutwardSign * 560.f) + FwdDir * 240.f + FVector(0.f, 0.f, 285.f);
    const FVector SpinVel = FwdDir * (OutwardSign * 9.5f) + FVector(0.f, 0.f, OutwardSign * 6.8f);
    HalfMesh->SetPhysicsLinearVelocity(FlingVel, false);
    HalfMesh->SetPhysicsAngularVelocityInRadians(SpinVel, false);
    HalfMesh->WakeAllRigidBodies();
}

void ASupportBeamBrute::FlingBrokenHalvesWithPhysics()
{
    if (bHalvesFlung) return;
    bHalvesFlung = true;
    bPrimaryWeaponDropped = true;

    FlingSingleHalf(BrokenBeamLeftMesh, TEXT("LeftHand"), -1.f);
    FlingSingleHalf(BrokenBeamRightMesh, TEXT("RightHand"), 1.f);
}

void ASupportBeamBrute::EnterPhase2Unarmed()
{
    if (!HasAuthority()) return;
    if (!bHalvesSwapped) SwapBeamToBrokenHalves(false);
    if (!bHalvesFlung) FlingBrokenHalvesWithPhysics();

    BeamPhase = ESupportBeamPhase::Unarmed;
    ApplyPhaseProfile(ESupportBeamPhase::Unarmed);
    // Explode straight into Phase-2 enraged pressure right after flinging the broken beam (2.60s break already drained melee Cooldown to 0!)
    ChargeCooldownRemaining = FMath::Min(ChargeCooldownRemaining, 1.0f);
    if (State != ENurseState::Dead)
    {
        if (GetNetMode() != NM_DedicatedServer)
        {
            if (auto* Animation = GetBlendedAnimation())
            {
                UAnimSequence* TargetClip = (State == ENurseState::Chase && WalkClip) ? WalkClip.Get() : IdleClip.Get();
                if (TargetClip) Animation->TransitionTo(TargetClip, true, false, 0.24f);
            }
        }
    }
    ForceNetUpdate();
}

void ASupportBeamBrute::OnRep_BeamPhase()
{
    ApplyPhaseProfile(BeamPhase);
    if (BeamPhase == ESupportBeamPhase::Breaking)
    {
        bBreakSoundTriggered = false;
        const double SyncedNow = CurrentSyncedServerTime();
        BeamBreakElapsed = (BeamBreakStartServerTime > 0.f && SyncedNow >= BeamBreakStartServerTime)
            ? float(SyncedNow - BeamBreakStartServerTime)
            : 0.f;

        if (GetNetMode() != NM_DedicatedServer && BeamBreakClip)
        {
            if (auto* Animation = GetBlendedAnimation())
            {
                Animation->TransitionTo(BeamBreakClip, false, true, 0.12f);
                Animation->SetCombatTime(FMath::Clamp(BeamBreakElapsed, 0.f, BeamBreakClip->GetPlayLength()));
            }
        }
        if (BeamBreakElapsed >= BeamSnapTimeSeconds) SwapBeamToBrokenHalves(false);
        if (BeamBreakElapsed >= BeamFlingTimeSeconds) FlingBrokenHalvesWithPhysics();
    }
    else if (BeamPhase == ESupportBeamPhase::Unarmed)
    {
        bPrimaryWeaponDropped = true;
        if (PrimaryWeaponMesh)
        {
            PrimaryWeaponMesh->SetVisibility(false);
            PrimaryWeaponMesh->SetHiddenInGame(true);
            PrimaryWeaponMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        }
        if (!bHalvesFlung)
        {
            // Late-joiner arriving after Phase 2 already started: keep flung halves cleanly hidden
            bHalvesSwapped = true;
            bHalvesFlung = true;
            for (UStaticMeshComponent* M : {BrokenBeamLeftMesh.Get(), BrokenBeamRightMesh.Get()})
            {
                if (!M) continue;
                M->SetVisibility(false);
                M->SetHiddenInGame(true);
                M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            }
        }
        if (State != ENurseState::Dead && GetNetMode() != NM_DedicatedServer)
        {
            if (auto* Animation = GetBlendedAnimation())
            {
                UAnimSequence* TargetClip = (State == ENurseState::Chase && WalkClip) ? WalkClip.Get() : IdleClip.Get();
                if (TargetClip) Animation->TransitionTo(TargetClip, true, false, 0.24f);
            }
        }
    }
}

float ASupportBeamBrute::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
{
    if (HasAuthority() && State != ENurseState::Dead && Damage > 0.f)
    {
        // Priority 1: If bullet hit intact crushed steel helmet/head, let Mine-Family Helmet Passive handle it cleanly!
        if (bHelmetBlocksFirstHeadshot && Event.IsOfType(FPointDamageEvent::ClassID))
        {
            const auto& Pt = static_cast<const FPointDamageEvent&>(Event);
            const bool bHelmetIntact = MinerHelmet && !MinerHelmet->IsDropped();
            const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
            if ((bHelmetIntact || Now <= HelmetBlockGraceUntil) && IsHeadOrHelmetHit(Pt.HitInfo))
                return Super::TakeDamage(Damage, Event, EventInstigator, Causer);
        }

        // Priority 2: Phase 1 Frontal +/-75 deg Physical/Ranged Support-Beam Shield (50% absorbed by 840 BeamDurability!)
        if (BeamPhase == ESupportBeamPhase::Armed && BeamDurability > 0.f)
        {
            const UDamageType* DT = Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr;
            const bool bBypassesShield =
                CombatFormulaRuntime::IsMagic(DT) ||
                CombatFormulaRuntime::IsFire(DT) ||
                (DT && (DT->IsA<UStatusMagicDamage>() || DT->IsA<UCombatDirectDamage>()));

            if (!bBypassesShield)
            {
                FVector HitFromDir = FVector::ZeroVector;
                FVector ImpactLoc = PrimaryWeaponMesh ? PrimaryWeaponMesh->GetComponentLocation() : (GetActorLocation() + GetActorForwardVector() * 48.f + FVector(0.f, 0.f, 118.f));

                if (Event.IsOfType(FPointDamageEvent::ClassID))
                {
                    const auto& Pt = static_cast<const FPointDamageEvent&>(Event);
                    if (Pt.HitInfo.bBlockingHit) ImpactLoc = FVector(Pt.HitInfo.ImpactPoint);
                    HitFromDir = -Pt.ShotDirection.GetSafeNormal2D();
                    if (HitFromDir.IsNearlyZero())
                        HitFromDir = (ImpactLoc - GetActorLocation()).GetSafeNormal2D();
                }
                else if (Causer)
                {
                    HitFromDir = (Causer->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
                }
                else if (EventInstigator && EventInstigator->GetPawn())
                {
                    HitFromDir = (EventInstigator->GetPawn()->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
                }

                const float CosHalfAngle = FMath::Cos(FMath::DegreesToRadians(BeamShieldHalfAngleDeg));
                const float ForwardDot = FVector::DotProduct(GetActorForwardVector().GetSafeNormal2D(), HitFromDir);
                if (!HitFromDir.IsNearlyZero() && ForwardDot >= CosHalfAngle)
                {
                    const float Absorbed = Damage * BeamShieldReductionRatio;
                    const float PassThrough = FMath::Max(1.f, Damage - Absorbed);
                    Combat->Threat.Record(this, MonsterTargeting::DamageSourcePawn(EventInstigator,Causer),
                        FMath::Min(BeamDurability,Absorbed));
                    BeamDurability = FMath::Max(0.f, BeamDurability - Absorbed);
                    MulticastBeamGuardImpact(ImpactLoc, HitFromDir);

                    if (auto* AI = Cast<AMonsterAIController>(GetController()))
                        AI->RememberDamage(EventInstigator ? EventInstigator->GetPawn().Get() : Cast<APawn>(Causer));

                    const float Applied = Super::TakeDamage(PassThrough, Event, EventInstigator, Causer);
                    if (State != ENurseState::Dead && (BeamDurability <= 0.f || Health <= MaxHealth * BeamBreakHealthThresholdRatio))
                        BeginBeamBreakTransition();
                    return Applied;
                }
            }
        }
    }

    const float Applied = Super::TakeDamage(Damage, Event, EventInstigator, Causer);
    // Dual trigger: crossing <=50% HP ALWAYS triggers violent beam snap & Phase 2 enrage even on flank/magic hits!
    if (HasAuthority() && State != ENurseState::Dead && BeamPhase == ESupportBeamPhase::Armed &&
        (BeamDurability <= 0.f || Health <= MaxHealth * BeamBreakHealthThresholdRatio))
    {
        BeginBeamBreakTransition();
    }
    return Applied;
}

bool ASupportBeamBrute::CanMinerAttackTarget(APawn* Victim) const
{
    if (IsBeamBreaking() || IsCharging()) return false;
    return Super::CanMinerAttackTarget(Victim) || CanStartCharge(Victim);
}

float ASupportBeamBrute::MinerCombatStoppingRange() const
{
    if (IsBeamBreaking() || IsCharging()) return 9999.f;
    if (APawn* TargetPawn = CombatTarget(); IsValid(TargetPawn) && !HasMeleeSight(TargetPawn))
        return 65.f;
    const float BaseDist = MonsterCombatTuning::AttackDistance(AttackRange);
    // Keep relentless close pressure inside melee reach (Ready: 238/183 cm; Cooldown: 185/130 cm) matching aggressive mine peers!
    return AttackCooldownReady() ? FMath::Max(115.f, BaseDist - 42.f) : FMath::Max(105.f, BaseDist - 95.f);
}

bool ASupportBeamBrute::PrepareAttack(APawn* Victim)
{
    if (!HasAuthority() || !IsValid(Victim) || IsBeamBreaking() || IsCharging() || State == ENurseState::Dead)
        return false;
    ApplyPhaseProfile(BeamPhase);
    bSlamFXTriggered = false;

    // Phase 1 Armed: alternate cleanly between Massive Forward Push (BeamThrust) and Wide 145-deg Horizontal Sweep (BeamSweep)!
    if (BeamPhase == ESupportBeamPhase::Armed)
    {
        const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
        const FVector Off = Aim - GetActorLocation();
        const float Dist2D = Off.Size2D();
        const float FwdDot = FVector::DotProduct(GetActorForwardVector().GetSafeNormal2D(), Off.GetSafeNormal2D());
        const bool bPreferSweep = BeamSweepClip != nullptr && (bNextArmedAttackSweep || (Dist2D <= BeamSweepReachCM && FwdDot < 0.90f));
        const bool bUseSweep = bPreferSweep && Dist2D <= (BeamSweepReachCM + MeleeReachGraceCM);
        bNextArmedAttackSweep = !bUseSweep;

        ActiveArmedAttackStyle = bUseSweep ? 1 : 0;
        if (++ArmedAttackSerial == 0) ArmedAttackSerial = 1;
        HandledArmedAttackSerial = ArmedAttackSerial;

        // Lock AttackVariants to the single chosen clip so ANurseZombie::SetState(Attack) never random-picks the other one!
        // Scale ContactTime / ContactEnd / SwingSoundTime by / ArmedAttackPlayRate (1.50x) for exact 1-frame hit sync!
        const float Rate = ActiveAttackPlayRate();
        AttackVariants.Reset();
        if (bUseSweep)
        {
            AttackClip = BeamSweepClip;
            AttackVariants.Add(BeamSweepClip);
            ContactTime = 0.66f / Rate;
            ContactEnd = 0.92f / Rate;
            SwingSoundTime = 0.44f / Rate;
            SwingAttackSound = BeamSweepSound ? BeamSweepSound : BeamThrustSound;
            MeleeKnockbackSpeed = 590.f;
            MeleeKnockbackLift = 155.f;
        }
        else if (BeamThrustClip)
        {
            AttackClip = BeamThrustClip;
            AttackVariants.Add(BeamThrustClip);
            ContactTime = 0.68f / Rate;
            ContactEnd = 0.88f / Rate;
            SwingSoundTime = 0.50f / Rate;
            SwingAttackSound = BeamSweepSound ? BeamSweepSound : BeamThrustSound;
            MeleeKnockbackSpeed = 720.f;
            MeleeKnockbackLift = 185.f;
        }
        ForceNetUpdate();
    }
    return true;
}

float ASupportBeamBrute::ActiveAttackPlayRate() const
{
    return (BeamPhase == ESupportBeamPhase::Armed) ? FMath::Clamp(ArmedAttackPlayRate, 0.5f, 2.5f) : 1.0f;
}

float ASupportBeamBrute::GetAttackDuration() const
{
    return AttackClip ? (AttackClip->GetPlayLength() / ActiveAttackPlayRate()) : 0.f;
}

void ASupportBeamBrute::SetAttackAnimationTime(float Seconds)
{
    const float Rate = ActiveAttackPlayRate();
    ActiveAttackTime = Seconds;
    if (auto* Animation = GetBlendedAnimation())
        Animation->SetCombatTime(Seconds * Rate);
    if (State == ENurseState::Attack && !bSwingSoundPlayed && Seconds >= SwingSoundTime)
    {
        bSwingSoundPlayed = true;
        if (GetNetMode() != NM_DedicatedServer && SwingAttackSound)
        {
            const float Pitch = (Rate > 1.15f) ? FMath::FRandRange(1.04f, 1.12f) : FMath::FRandRange(0.96f, 1.05f);
            UGameplayStatics::PlaySoundAtLocation(this, SwingAttackSound, GetActorLocation() + FVector(0.f, 0.f, 125.f), 1.05f, Pitch, 0.f, GetCachedSoundAttenuation(1650.f));
        }
    }
}

void ASupportBeamBrute::OnRep_ArmedAttackSerial()
{
    if (HasAuthority() || ArmedAttackSerial == HandledArmedAttackSerial) return;
    HandledArmedAttackSerial = ArmedAttackSerial;
    if (BeamPhase != ESupportBeamPhase::Armed) return;

    UAnimSequence* Chosen = (ActiveArmedAttackStyle == 1 && BeamSweepClip) ? BeamSweepClip.Get() : BeamThrustClip.Get();
    if (!Chosen) return;
    const float Rate = ActiveAttackPlayRate();
    AttackClip = Chosen;
    AttackVariants.Reset();
    AttackVariants.Add(Chosen);
    if (ActiveArmedAttackStyle == 1)
    {
        SwingSoundTime = 0.44f / Rate;
        SwingAttackSound = BeamSweepSound ? BeamSweepSound : BeamThrustSound;
    }
    else
    {
        SwingSoundTime = 0.50f / Rate;
        SwingAttackSound = BeamSweepSound ? BeamSweepSound : BeamThrustSound;
    }

    // Sync animation immediately if parent OnRep_State(Attack) already fired before OnRep_ArmedAttackSerial!
    if (State == ENurseState::Attack && GetNetMode() != NM_DedicatedServer && !IsBeamBreaking() && !IsCharging())
    {
        if (auto* Animation = GetBlendedAnimation())
        {
            Animation->TransitionTo(Chosen, false, true, 0.04f);
            if (ActiveAttackTime > 0.f)
                Animation->SetCombatTime(FMath::Min(ActiveAttackTime * Rate, Chosen->GetPlayLength()));
        }
    }
}

void ASupportBeamBrute::ExecutePhase1BeamSweep()
{
    if (!HasAuthority() || bMinerMeleeConsumed) return;
    bMinerMeleeConsumed = true;

    const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
    const FVector Right = GetActorRightVector().GetSafeNormal2D();
    const float MaxSweepReach = BeamSweepReachCM + MeleeReachGraceCM;

    // Ice wall check first
    if (APawn* Primary = CombatTarget(); IsValid(Primary))
    {
        if (IceWallCombat::ApplyMelee(this, Primary, MaxSweepReach, AttackDamage, 0.40f))
            return;
    }

    // Wide 156-degree horizontal timber cleave hitting all players in front +/-78 deg cone!
    bool bAnyHit = false;
    const float MinCos = FMath::Cos(FMath::DegreesToRadians(78.f));
    if (UWorld* World = GetWorld())
    {
        for (TActorIterator<APawn> It(World); It; ++It)
        {
            APawn* Candidate = *It;
            if (!IsValid(Candidate) || Candidate == this || !Candidate->IsPlayerControlled() || MonsterTargeting::IsDownedArtisan(Candidate))
                continue;
            const FVector Aim = VillageDefenseCombat::Aim(Candidate, GetActorLocation());
            const FVector Off = Aim - GetActorLocation();
            const float Dist2D = Off.Size2D();
            if (Dist2D > MaxSweepReach || FMath::Abs(Off.Z) > 130.f) continue;
            if (Dist2D > 45.f && FVector::DotProduct(Fwd, Off.GetSafeNormal2D()) < MinCos) continue;
            if (!HasMeleeSight(Candidate)) continue;

            const float Applied = ApplyMeleeDamage(Candidate);
            if (Applied > 0.f)
            {
                bAnyHit = true;
                // Add strong lateral right->left sweeping impulse matching the +50% faster 145-deg horizontal cleave!
                if (auto* VictimChar = Cast<ACharacter>(Candidate))
                    VictimChar->LaunchCharacter((-Right * 320.f + Fwd * 260.f + FVector(0.f, 0.f, 85.f)), false, false);
            }
        }
    }
    if (!bAnyHit)
    {
        if (APawn* Victim = CombatTarget(); IsValid(Victim))
        {
            if (auto* Wall = VillageDefenseCombat::Blocking(this, Victim))
            {
                const FVector Aim = VillageDefenseCombat::Aim(Wall, GetActorLocation());
                if (FVector::Dist2D(Aim, GetActorLocation()) <= MaxSweepReach + 35.f)
                {
                    ApplyMeleeDamage(Wall);
                    bAnyHit = true;
                }
            }
        }
    }
    if (bAnyHit) ++SuccessfulHits;
}

void ASupportBeamBrute::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    if ((IsBeamBreaking() || IsCharging()) && State != ENurseState::Dead)
        return;
    if (State == ENurseState::Attack)
    {
        bMinerMeleeConsumed = false;
        bSwingSoundPlayed = false;
        bSlamFXTriggered = false;
        ActiveAttackTime = 0.f;
    }
    if (State == ENurseState::Idle && !IdleVariants.IsEmpty())
        Clip = PickRandomVariant(IdleVariants, Clip, LastIdleVariant);
    else if (State == ENurseState::Chase && !WalkVariants.IsEmpty())
        Clip = PickRandomVariant(WalkVariants, Clip, LastWalkVariant);
    else if (State == ENurseState::Attack && !AttackVariants.IsEmpty())
        Clip = PickRandomVariant(AttackVariants, Clip, LastAttackVariant);
    else if (State == ENurseState::Stagger && !StaggerVariants.IsEmpty())
        Clip = PickRandomVariant(StaggerVariants, Clip, LastStaggerVariant);

    if (auto* Animation = GetBlendedAnimation(); Animation && Clip)
    {
        const bool bIsLoco = (State == ENurseState::Idle || State == ENurseState::Chase || State == ENurseState::Recovery);
        FMonsterClipTransition Settings;
        // Keep outgoing Walk/Idle stepping smoothly during Idle<->Walk crossfades (zero mid-stride freeze!)
        Settings.bContinueOutgoingLoop = bIsLoco && bLoop;
        float BlendSec = AnimationBlendSeconds;
        if (State == ENurseState::Attack)
            BlendSec = 0.12f;
        else if (PrevBruteState == ENurseState::Stagger || PrevBruteState == ENurseState::Attack)
            BlendSec = 0.22f;
        else if (bIsLoco)
            BlendSec = 0.22f;
        Animation->TransitionTo(Clip, bLoop, !bLoop, BlendSec, Settings);
    }
}

void ASupportBeamBrute::StartHitPresentation(UAnimSequence* Clip, float Duration)
{
    if (IsBeamBreaking() || State == ENurseState::Dead) return;
    UAnimSequence* UseClip = (BeamPhase == ESupportBeamPhase::Unarmed)
        ? (UnarmedHitClip ? UnarmedHitClip.Get() : Clip)
        : (ArmedHitClip ? ArmedHitClip.Get() : Clip);
    if (!UseClip) UseClip = HitReactionClip.Get();
    if (!UseClip) return;

    ActiveBruteHitDuration = FMath::Max(0.25f, Duration);
    if (auto* Animation = GetBlendedAnimation())
    {
        const bool bParried = Combat && Combat->IsParryReaction();
        if (bParried)
        {
            Animation->BeginHitReaction(UseClip, Combat->GetParryDirection(), true, 0.05f);
        }
        else
        {
            // Direct snapshot-blended combat-clock transition (0.09s smooth crossfade, zero 0.0s hard snap!)
            Animation->TransitionTo(UseClip, false, true, 0.09f);
            Animation->SetCombatTime(0.f);
            Animation->SetControlledBlendTime(0.f);
        }
    }
}

void ASupportBeamBrute::SetHitPresentationTime(UAnimSequence* Clip, float Elapsed, float Remaining)
{
    if (IsBeamBreaking() || State == ENurseState::Dead) return;
    auto* Animation = GetBlendedAnimation();
    if (!Animation) return;

    const bool bParried = Combat && Combat->IsParryReaction();
    if (bParried)
    {
        Animation->SetHitReactionTime(FMath::Max(0.f, Elapsed - 0.10f), Remaining);
        return;
    }

    UAnimSequence* ActiveSeq = Animation->ActiveClip.Get();
    if (!ActiveSeq) return;
    const float Len = FMath::Max(0.10f, ActiveSeq->GetPlayLength());
    const float TotalDur = FMath::Max(0.15f, Elapsed + FMath::Max(0.f, Remaining));
    constexpr float AuthImpactPeak = 0.18f;

    float SampleT = 0.f;
    if (Combat && Combat->IsImmobileReaction())
    {
        // Frozen / Petrified: ease smoothly to recoil peak and hold
        SampleT = FMath::Min(Elapsed, AuthImpactPeak);
    }
    else if (Combat && Combat->bStunned)
    {
        // Stun lead-in: play smooth 0..0.18s impact recoil until MonsterStunPresentation hands off (0.16s blend) to looping DizzyClip
        SampleT = FMath::Min(Elapsed, AuthImpactPeak + 0.14f);
    }
    else
    {
        // Poise-break / hard stagger: play 100% CONTINUOUSLY across the entire 1.15s V8 clip (ZERO 0.10->0.55s teleport jump!)
        const float ImpactWindow = FMath::Min(AuthImpactPeak, TotalDur * 0.24f);
        if (Elapsed <= ImpactWindow)
        {
            const float U = FMath::Clamp(Elapsed / FMath::Max(0.01f, ImpactWindow), 0.f, 1.f);
            SampleT = AuthImpactPeak * U;
        }
        else
        {
            const float RemDur = FMath::Max(0.05f, TotalDur - ImpactWindow);
            const float U = FMath::Clamp((Elapsed - ImpactWindow) / RemDur, 0.f, 1.f);
            SampleT = FMath::Lerp(AuthImpactPeak, Len, U);
        }
    }
    Animation->SetCombatTime(FMath::Clamp(SampleT, 0.f, Len));
    Animation->SetControlledBlendTime(Elapsed);
}

// ============================================================================
// Dual-Phase Bull-Rush Charge (Armed Battering-Ram / Enraged Unarmed Shoulder-Check)
// ============================================================================
UAnimSequence* ASupportBeamBrute::ActiveChargeClip() const
{
    return bChargeUsesBeam ? ArmedChargeClip.Get() : UnarmedChargeClip.Get();
}

bool ASupportBeamBrute::CanStartCharge(APawn* Victim) const
{
    if (!IsValid(Victim) || State == ENurseState::Dead || State == ENurseState::Stagger || State == ENurseState::Attack)
        return false;
    if (IsBeamBreaking() || IsCharging() || ChargeCooldownRemaining > 0.f)
        return false;

    const bool bArmed = (BeamPhase == ESupportBeamPhase::Armed);
    if (bArmed ? !ArmedChargeClip : !UnarmedChargeClip)
        return false;

    const UCharacterMovementComponent* Move = GetCharacterMovement();
    if (!Move || !Move->IsMovingOnGround())
        return false;
    if (const auto* StatusComp = FindComponentByClass<UCombatStatusFormula>(); StatusComp && StatusComp->BlocksMovement())
        return false;

    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float Dist2D = FVector::Dist2D(Aim, GetActorLocation());
    const float MaxRange = bArmed ? ArmedChargeMaxRangeCM : UnarmedChargeMaxRangeCM;
    if (Dist2D < ChargeMinRangeCM || Dist2D > MaxRange)
        return false;
    if (FMath::Abs(Aim.Z - GetActorLocation().Z) > 110.f)
        return false;
    if (!HasMeleeSight(Victim))
        return false;

    FVector DummyDir;
    return BuildChargeDirection(Victim, DummyDir);
}

bool ASupportBeamBrute::ShouldStartCharge(APawn* Victim) const
{
    // Prefer close melee when target is already inside melee reach; launch Charge at mid/long range!
    if (Super::CanMinerAttackTarget(Victim))
        return false;
    return CanStartCharge(Victim);
}

bool ASupportBeamBrute::BuildChargeDirection(const APawn* Victim, FVector& OutDirection) const
{
    OutDirection = FVector::ZeroVector;
    if (!IsValid(Victim) || !GetWorld()) return false;

    const UCapsuleComponent* Cap = GetCapsuleComponent();
    const UCharacterMovementComponent* Move = GetCharacterMovement();
    if (!Cap || !Move) return false;

    const FVector Start = GetActorLocation();
    const FVector TargetLoc = Victim->GetActorLocation();
    const float HalfH = Cap->GetScaledCapsuleHalfHeight();
    const float CapR = Cap->GetScaledCapsuleRadius();
    const float Speed = FMath::Max(100.f, EffectiveChargeSpeedCM());

    FVector Planar = TargetLoc - Start;
    Planar.Z = 0.f;
    const float Dist = Planar.Size();
    if (Dist < 80.f) return false;

    // Gentle capped target lead so strafing players feel pressured yet can still sidestep cleanly
    FVector Vel = Victim->GetVelocity();
    Vel.Z = 0.f;
    const float TravelT = FMath::Clamp(Dist / Speed, 0.f, 0.85f);
    const FVector Lead = (Vel * (TravelT * 0.42f)).GetClampedToMaxSize(130.f);

    FCollisionQueryParams Params(SCENE_QUERY_STAT(SupportBeamChargeCorridor), false, this);
    Params.AddIgnoredActor(Victim);
    const FCollisionShape Shape = FCollisionShape::MakeCapsule(FMath::Max(16.f, CapR - 4.f), FMath::Max(CapR, HalfH - 12.f));
    const FCollisionResponseParams Response(Cap->GetCollisionResponseToChannels());

    for (int32 Try = 0; Try < 2; ++Try)
    {
        const FVector Aim = (Try == 0) ? (TargetLoc + Lead) : TargetLoc;
        FVector Dir = Aim - Start;
        Dir.Z = 0.f;
        if (Dir.SizeSquared() < 64.f) continue;
        Dir.Normalize();

        // Check mid-point floor walkability & unobstructed launch corridor (at least 260 cm clear ahead)
        const float CheckDist = FMath::Min(Dist, 320.f);
        const FVector ProbePt = Start + Dir * CheckDist;
        FHitResult FloorHit;
        FCollisionObjectQueryParams StaticObjParams(ECollisionChannel::ECC_WorldStatic);
        if (!GetWorld()->LineTraceSingleByObjectType(FloorHit, ProbePt + FVector(0.f, 0.f, 120.f), ProbePt - FVector(0.f, 0.f, 280.f), StaticObjParams, Params)
            || !Move->IsWalkable(FloorHit))
            continue;
        if (FMath::Abs(FloorHit.ImpactPoint.Z - (Start.Z - HalfH)) > 95.f)
            continue;

        FHitResult BlockHit;
        const FVector SweepEnd = FloorHit.ImpactPoint + FVector(0.f, 0.f, HalfH + 4.f);
        if (GetWorld()->SweepSingleByChannel(BlockHit, Start, SweepEnd, FQuat::Identity, Cap->GetCollisionObjectType(), Shape, Params, Response))
            continue;

        OutDirection = Dir;
        return true;
    }
    return false;
}

bool ASupportBeamBrute::StartCharge(APawn* Victim)
{
    if (!HasAuthority() || !CanStartCharge(Victim))
        return false;

    ApplyPhaseProfile(BeamPhase);
    ChargeLockedTarget = Victim;
    bChargeUsesBeam = (BeamPhase == ESupportBeamPhase::Armed) ? 1 : 0;
    ChargeCooldownRemaining = bChargeUsesBeam ? ArmedChargeCooldownSeconds : UnarmedChargeCooldownSeconds;
    bChargeImpactConsumed = false;
    ChargeBlockedSeconds = 0.f;
    ChargeStepDustAccum = 0.f;

    FVector InitialDir = (Victim->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
    if (!InitialDir.IsNearlyZero())
    {
        ChargeDirection = InitialDir;
        SetActorRotation(FRotator(0.f, InitialDir.Rotation().Yaw, 0.f));
    }

    if (auto* AI = Cast<AMonsterAIController>(GetController()))
        AI->StopMovement();
    if (UCharacterMovementComponent* Move = GetCharacterMovement())
        Move->StopMovementImmediately();

    SetChargeState(ESupportBeamChargeState::Windup);
    MulticastChargeCue(0, GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 109.f), ChargeDirection);
    return true;
}

void ASupportBeamBrute::SetChargeState(ESupportBeamChargeState Next)
{
    if (ChargeState == ESupportBeamChargeState::Rush && Next != ESupportBeamChargeState::Rush)
        StopChargeMotion();

    ChargeState = Next;
    ChargeStateElapsed = 0.f;
    if (HasAuthority())
    {
        ChargeStateStartServerTime = float(CurrentSyncedServerTime());
        ForceNetUpdate();
    }

    if (GetNetMode() != NM_DedicatedServer)
    {
        if (auto* Animation = GetBlendedAnimation())
        {
            if (Next == ESupportBeamChargeState::None)
            {
                if (State != ENurseState::Dead && State != ENurseState::Stagger && !IsBeamBreaking())
                {
                    UAnimSequence* TargetClip = (State == ENurseState::Chase && WalkClip) ? WalkClip.Get() : IdleClip.Get();
                    if (TargetClip) Animation->TransitionTo(TargetClip, true, false, 0.22f);
                }
            }
            else if (UAnimSequence* Clip = ActiveChargeClip())
            {
                const float LoopDur = bChargeUsesBeam ? ArmedChargeRushLoopDurationSeconds : ChargeRushLoopDurationSeconds;
                const float StartT = (Next == ESupportBeamChargeState::Windup)
                    ? 0.f
                    : (Next == ESupportBeamChargeState::Rush ? ChargeRushLoopStartSeconds : (ChargeRushLoopStartSeconds + LoopDur));
                const float ChargeBlend = (Next == ESupportBeamChargeState::Windup) ? 0.14f : (Next == ESupportBeamChargeState::Rush ? 0.08f : 0.10f);
                Animation->TransitionTo(Clip, false, true, ChargeBlend);
                Animation->SetCombatTime(FMath::Clamp(StartT, 0.f, Clip->GetPlayLength()));
            }
        }
    }
}

void ASupportBeamBrute::OnRep_ChargeState()
{
    if (HasAuthority()) return;
    if (ChargeState == ESupportBeamChargeState::None)
    {
        SetChargeState(ESupportBeamChargeState::None);
        return;
    }
    const double SyncedNow = CurrentSyncedServerTime();
    ChargeStateElapsed = (ChargeStateStartServerTime > 0.f && SyncedNow >= ChargeStateStartServerTime)
        ? float(SyncedNow - ChargeStateStartServerTime)
        : 0.f;
    if (GetNetMode() != NM_DedicatedServer)
    {
        if (auto* Animation = GetBlendedAnimation(); Animation && ActiveChargeClip())
        {
            UAnimSequence* Clip = ActiveChargeClip();
            Animation->TransitionTo(Clip, false, true, 0.08f);
            float T = 0.f;
            const float LoopDur = bChargeUsesBeam ? ArmedChargeRushLoopDurationSeconds : ChargeRushLoopDurationSeconds;
            if (ChargeState == ESupportBeamChargeState::Windup)
                T = FMath::Clamp(ChargeStateElapsed, 0.f, ChargeWindupSeconds);
            else if (ChargeState == ESupportBeamChargeState::Rush)
                T = ChargeRushLoopStartSeconds + FMath::Fmod(ChargeStateElapsed, FMath::Max(0.1f, LoopDur));
            else
                T = FMath::Clamp(ChargeRushLoopStartSeconds + LoopDur + ChargeStateElapsed, 0.f, Clip->GetPlayLength());
            Animation->SetCombatTime(T);
        }
    }
}

void ASupportBeamBrute::StopChargeMotion()
{
    if (ChargeMotionID && GetCharacterMovement())
    {
        GetCharacterMovement()->RemoveRootMotionSourceByID(ChargeMotionID);
        GetCharacterMovement()->StopMovementImmediately();
    }
    ChargeMotionID = 0;
}

void ASupportBeamBrute::CancelCharge()
{
    StopChargeMotion();
    ChargeLockedTarget.Reset();
    bChargeImpactConsumed = true;
    if (ChargeState != ESupportBeamChargeState::None)
        SetChargeState(ESupportBeamChargeState::None);
}

void ASupportBeamBrute::BeginChargeRush()
{
    if (!HasAuthority()) return;
    FVector Dir = ChargeDirection;
    if (APawn* LockedPawn = ChargeLockedTarget.Get(); IsValid(LockedPawn))
    {
        FVector Computed;
        if (BuildChargeDirection(LockedPawn, Computed))
        {
            Dir = Computed;
        }
        else if (Dir.IsNearlyZero())
        {
            // Target stepped behind cover during windup and we have no validated corridor — abort cleanly into Recover.
            bChargeImpactConsumed = true;
            SetChargeState(ESupportBeamChargeState::Recover);
            return;
        }
    }
    if (Dir.IsNearlyZero())
    {
        CancelCharge();
        return;
    }

    ChargeDirection = Dir.GetSafeNormal2D();
    SetActorRotation(FRotator(0.f, ChargeDirection.Rotation().Yaw, 0.f));
    ChargeStartLoc = ChargePrevLoc = GetActorLocation();
    ChargeBlockedSeconds = 0.f;
    ChargeStepDustAccum = 0.f;

    const float MaxDist = bChargeUsesBeam ? ArmedChargeDistanceCM : UnarmedChargeDistanceCM;
    const float Speed = EffectiveChargeSpeedCM();
    float StatusMul = 1.f;
    if (const auto* StatusComp = FindComponentByClass<UCombatStatusFormula>())
        StatusMul = FMath::Clamp(StatusComp->MovementMultiplier(), 0.f, 1.f);

    if (UCharacterMovementComponent* Move = GetCharacterMovement())
    {
        TSharedPtr<FRootMotionSource_ConstantForce> Motion = MakeShared<FRootMotionSource_ConstantForce>();
        Motion->InstanceName = TEXT("SupportBeamBruteCharge");
        Motion->Priority = 500;
        Motion->AccumulateMode = ERootMotionAccumulateMode::Override;
        Motion->Duration = MaxDist / FMath::Max(100.f, Speed) + 0.15f;
        Motion->bInLocalSpace = false;
        Motion->Force = ChargeDirection * (Speed * StatusMul);
        Motion->Settings.SetFlag(ERootMotionSourceSettingsFlags::IgnoreZAccumulate);
        Motion->FinishVelocityParams.Mode = ERootMotionFinishVelocityMode::ClampVelocity;
        Motion->FinishVelocityParams.ClampVelocity = 0.f;
        UMonsterCharacterMovementComponent::GuardTravel(this, Motion->Duration);
        ChargeMotionID = Move->ApplyRootMotionSource(Motion);
    }

    if (!ChargeMotionID)
    {
        SetChargeState(ESupportBeamChargeState::Recover);
        return;
    }
    SetChargeState(ESupportBeamChargeState::Rush);
    MulticastChargeCue(1, GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 109.f), ChargeDirection);
}

void ASupportBeamBrute::ApplyChargeImpactToVictim(AActor* Victim, const FVector& ImpactPoint, const FVector& ImpactDir)
{
    if (!HasAuthority() || !IsValid(Victim) || bChargeImpactConsumed || !GetWorld()) return;
    bChargeImpactConsumed = true;

    // Exact +25% Charge Damage when Unarmed (Armed: 52 * 1.60 = 83; Unarmed: 65 * 1.60 = 104!)
    const float RawChargeDmg = FMath::RoundToFloat(EffectiveAttackPower() * ChargeDamageMultiplier);
    const float FinalChargeDmg = MonsterDamageBalance::Limit(RawChargeDmg, 115.f);
    const FVector DirectPush = (ImpactDir.IsNearlyZero() ? GetActorForwardVector() : ImpactDir).GetSafeNormal2D();

    // Locate true static ground plane below impact (clamped to Brute's side of any solid blocker so 500 cm shockwave NEVER spawns behind cover!)
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 109.f;
    FVector SafeImpactXY = ImpactPoint;
    {
        FCollisionQueryParams ClampQ(SCENE_QUERY_STAT(SupportBeamChargeImpactClamp), false, this);
        ClampQ.AddIgnoredActor(Victim);
        if (const APawn* VicPawn = Cast<APawn>(Victim))
        {
            if (const APawn* VicBody = MonsterTargeting::ContactBody(VicPawn); VicBody && VicBody != Victim)
            {
                ClampQ.AddIgnoredActor(VicBody);
            }
        }
        FHitResult WallHit;
        const FVector BruteChest = GetActorLocation() + FVector(0.f, 0.f, 50.f);
        const FVector ImpactProbe(ImpactPoint.X, ImpactPoint.Y, GetActorLocation().Z + 50.f);
        if (MagicOcclusion::TraceBlocker(GetWorld(), BruteChest, ImpactProbe, ClampQ, WallHit, this))
        {
            SafeImpactXY = WallHit.ImpactPoint - DirectPush * 24.f;
        }
    }
    FVector GroundOrigin(SafeImpactXY.X, SafeImpactXY.Y, GetActorLocation().Z - HalfH);
    FVector GroundNormal = FVector::UpVector;
    {
        FHitResult FloorHit;
        FCollisionQueryParams FloorParams(SCENE_QUERY_STAT(SupportBeamChargeAoeFloor), false, this);
        FloorParams.AddIgnoredActor(Victim);
        FCollisionObjectQueryParams StaticObjParams(ECollisionChannel::ECC_WorldStatic);
        if (GetWorld()->LineTraceSingleByObjectType(FloorHit, GroundOrigin + FVector(0.f, 0.f, 110.f), GroundOrigin - FVector(0.f, 0.f, 260.f), StaticObjParams, FloorParams)
            && FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z >= 0.55f)
        {
            GroundOrigin = FloorHit.ImpactPoint;
            GroundNormal = FloorHit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
        }
    }

    auto ApplyParryableChargeHit = [&](AActor* HitTarget, const FVector& PushDir, bool bPrimary) -> bool
    {
        if (!IsValid(HitTarget) || !HitTarget->CanBeDamaged()) return false;
        const auto* Vitals = HitTarget->FindComponentByClass<UFPSCombatHealthComponent>();
        const float HealthBefore = Vitals ? Vitals->Health : 0.f;
        const FVector ContactPos = VillageDefenseCombat::Aim(HitTarget, GroundOrigin);
        FHitResult Hit(HitTarget, Cast<UPrimitiveComponent>(HitTarget->GetRootComponent()), ContactPos, -PushDir);
        Hit.TraceStart = GroundOrigin + FVector(0.f, 0.f, 45.f);
        Hit.TraceEnd = ContactPos;

        // UEnemyMeleeDamage with Causer=this & Instigator=GetController() hooks directly into UMeleeGuardComponent parry!
        const float Applied = UGameplayStatics::ApplyPointDamage(
            HitTarget, FinalChargeDmg, PushDir, Hit,
            GetController(), this, UEnemyMeleeDamage::StaticClass());

        // Receiver owns parry / dodge / shield block / immunity. Only apply 1.5s stun & launch if damage actually landed!
        const bool bDamageLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
        if (IsValid(HitTarget) && bDamageLanded && !MonsterTargeting::IsDownedArtisan(Cast<APawn>(HitTarget)))
        {
            ++SuccessfulHits;
            if (auto* VictimChar = Cast<ACharacter>(HitTarget))
            {
                const float KbSpd = bPrimary ? (bChargeUsesBeam ? 760.f : 920.f) : (bChargeUsesBeam ? 560.f : 680.f);
                const float LiftZ = bPrimary ? 215.f : 175.f;
                VictimChar->LaunchCharacter(PushDir * KbSpd + FVector(0.f, 0.f, LiftZ), false, false);
            }
            if (ChargeStunSeconds > 0.f)
            {
                if (auto* VictimStatus = UCombatStatusFormula::GetOrAdd(HitTarget))
                    VictimStatus->AddStun(ChargeStunSeconds);
            }
        }
        return (State == ENurseState::Dead || State == ENurseState::Stagger || IsBeamBreaking() || (Combat && Combat->IsParryReaction()));
    };

    // 1) Resolve direct charge impact first; if primary victim PARRIES the charge, stop the charge & cancel AOE!
    if (ApplyParryableChargeHit(Victim, DirectPush, true))
    {
        CancelCharge();
        return;
    }

    // 2) Charge landed -> detonate 5m (500 cm) parryable AOE shockwave + 1.5s stun to all hostile targets in radius!
    bool bInterruptedByAoeParry = false;
    if (ChargeAoeRadiusCM > 0.f)
    {
        TArray<APawn*> AreaOpponents;
        MonsterTargeting::GatherAreaOpponents(GetWorld(), GroundOrigin, ChargeAoeRadiusCM + 80.f, AreaOpponents);

        FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(SupportBeamChargeAoeSight), false, this);
        for (APawn* Opp : AreaOpponents)
            if (IsValid(Opp)) OcclusionQuery.AddIgnoredActor(Opp);

        for (APawn* Candidate : AreaOpponents)
        {
            if (!IsValid(Candidate) || Candidate == this || Candidate == Victim || !Candidate->CanBeDamaged())
                continue;
            if (!MonsterTargeting::IsLivingOpponent(Candidate))
                continue;

            const APawn* Body = MonsterTargeting::ContactBody(Candidate);
            float BodyRadius = 0.f, BodyHalfH = 0.f;
            if (Body) Body->GetSimpleCollisionCylinder(BodyRadius, BodyHalfH);
            const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
            const FVector FeetLoc = BodyLoc - FVector(0.f, 0.f, BodyHalfH);
            if (FMath::Abs(FeetLoc.Z - GroundOrigin.Z) > 180.f)
                continue;
            const float Dist2D = FVector::Dist2D(BodyLoc, GroundOrigin);
            if (Dist2D - BodyRadius > ChargeAoeRadiusCM)
                continue;

            const FVector ContactPt = FeetLoc + FVector(0.f, 0.f, 45.f);
            FHitResult BlockHit;
            if (MagicOcclusion::TraceBlocker(GetWorld(), GroundOrigin + GroundNormal * 20.f, ContactPt, OcclusionQuery, BlockHit, this))
                continue;

            FVector RadialPush = (BodyLoc - GroundOrigin).GetSafeNormal2D();
            if (RadialPush.IsNearlyZero()) RadialPush = DirectPush;

            if (ApplyParryableChargeHit(Candidate, RadialPush, false))
            {
                bInterruptedByAoeParry = true;
                break;
            }
        }
    }

    MulticastChargeImpact(GroundOrigin, GroundNormal, true, bChargeUsesBeam != 0);
    if (bInterruptedByAoeParry || State == ENurseState::Dead || State == ENurseState::Stagger || IsBeamBreaking())
        CancelCharge();
    else
        SetChargeState(ESupportBeamChargeState::Recover);
}

void ASupportBeamBrute::TryConsumeChargeSweepImpact()
{
    if (!HasAuthority() || bChargeImpactConsumed || !GetWorld()) return;

    const FVector Fwd = ChargeDirection.GetSafeNormal2D();
    const FVector Center = GetActorLocation() + Fwd * 62.f;
    const float HitRadius = bChargeUsesBeam ? 96.f : 76.f;

    // Ice wall check first
    if (APawn* Locked = ChargeLockedTarget.Get(); IsValid(Locked))
    {
        const float RawChargeDmg = FMath::RoundToFloat(EffectiveAttackPower() * ChargeDamageMultiplier);
        if (IceWallCombat::ApplyMelee(this, Locked, HitRadius + 65.f, RawChargeDmg, 0.50f))
        {
            bChargeImpactConsumed = true;
            MulticastChargeImpact(Center, -Fwd, false, bChargeUsesBeam != 0);
            SetChargeState(ESupportBeamChargeState::Recover);
            return;
        }
    }

    TArray<APawn*> Nearby;
    MonsterTargeting::GatherAreaOpponents(GetWorld(), Center, HitRadius + 150.f, Nearby);
    for (APawn* Candidate : Nearby)
    {
        if (!IsValid(Candidate) || Candidate == this || !MonsterTargeting::IsLivingOpponent(Candidate))
            continue;
        const FVector Aim = VillageDefenseCombat::Aim(Candidate, GetActorLocation());
        if (FMath::Abs(Aim.Z - GetActorLocation().Z) > 130.f) continue;
        const float Surface = Candidate->IsPlayerControlled() ? Candidate->GetSimpleCollisionRadius() : 0.f;
        if (FVector::Dist2D(Aim, Center) <= HitRadius + Surface)
        {
            if (!HasMeleeSight(Candidate)) continue;
            FCollisionQueryParams SweepOccQ(SCENE_QUERY_STAT(SupportBeamChargeSweepOcc), false, this);
            SweepOccQ.AddIgnoredActor(Candidate);
            if (const APawn* CandBody = MonsterTargeting::ContactBody(Candidate); CandBody && CandBody != Candidate)
            {
                SweepOccQ.AddIgnoredActor(CandBody);
            }
            FHitResult BlockHit;
            if (MagicOcclusion::TraceBlocker(GetWorld(), GetActorLocation() + FVector(0.f, 0.f, 50.f), Aim, SweepOccQ, BlockHit, this))
            {
                continue;
            }
            ApplyChargeImpactToVictim(Candidate, Aim, Fwd);
            return;
        }
    }
}

void ASupportBeamBrute::TickCharge(float DeltaSeconds)
{
    const double SyncedNow = CurrentSyncedServerTime();
    ChargeStateElapsed = (ChargeStateStartServerTime > 0.f && SyncedNow >= ChargeStateStartServerTime)
        ? float(SyncedNow - ChargeStateStartServerTime)
        : (ChargeStateElapsed + DeltaSeconds);

    UAnimSequence* Clip = ActiveChargeClip();
    if (GetNetMode() != NM_DedicatedServer && Clip)
    {
        if (auto* Animation = GetBlendedAnimation())
        {
            float AnimT = 0.f;
            const float LoopDur = bChargeUsesBeam ? ArmedChargeRushLoopDurationSeconds : ChargeRushLoopDurationSeconds;
            if (ChargeState == ESupportBeamChargeState::Windup)
            {
                AnimT = FMath::Clamp(ChargeStateElapsed, 0.f, ChargeWindupSeconds);
            }
            else if (ChargeState == ESupportBeamChargeState::Rush)
            {
                // ArmedCharge V11:   0.60 s/cycle (3.33 strides/s == 560 cm/s exact zero-slide @ 1.0x across 2-cycle 1.20 s loop!)
                // UnarmedCharge V12: 0.50 s/cycle (4.00 strides/s == 840 cm/s exact zero-slide @ 1.0x across 2-cycle 1.00 s loop!)
                AnimT = ChargeRushLoopStartSeconds + FMath::Fmod(ChargeStateElapsed, FMath::Max(0.1f, LoopDur));
            }
            else
            {
                AnimT = FMath::Clamp(ChargeRushLoopStartSeconds + LoopDur + ChargeStateElapsed, 0.f, Clip->GetPlayLength());
            }
            Animation->SetCombatTime(AnimT);
        }
        UpdateEquipmentVisuals(DeltaSeconds);
    }

    if (!HasAuthority()) return;

    if (const auto* StatusComp = FindComponentByClass<UCombatStatusFormula>(); StatusComp && StatusComp->BlocksMovement())
    {
        CancelCharge();
        return;
    }

    if (ChargeState == ESupportBeamChargeState::Windup)
    {
        if (UCharacterMovementComponent* Move = GetCharacterMovement())
            Move->StopMovementImmediately();
        if (APawn* LockedPawn = ChargeLockedTarget.Get(); IsValid(LockedPawn))
            FaceCombatTarget(LockedPawn, DeltaSeconds, 440.f);
        if (ChargeStateElapsed >= ChargeWindupSeconds)
            BeginChargeRush();
        return;
    }

    if (ChargeState == ESupportBeamChargeState::Rush)
    {
        const float Speed = EffectiveChargeSpeedCM();
        const float MaxDist = bChargeUsesBeam ? ArmedChargeDistanceCM : UnarmedChargeDistanceCM;
        const float MaxTime = MaxDist / FMath::Max(100.f, Speed);

        if (UCharacterMovementComponent* Move = GetCharacterMovement())
        {
            if (auto Motion = Move->GetRootMotionSourceByID(ChargeMotionID))
            {
                float StatusMul = 1.f;
                if (const auto* StatusComp = FindComponentByClass<UCombatStatusFormula>())
                    StatusMul = FMath::Clamp(StatusComp->MovementMultiplier(), 0.f, 1.f);
                StaticCastSharedPtr<FRootMotionSource_ConstantForce>(Motion)->Force = ChargeDirection * (Speed * StatusMul);
            }
        }

        TryConsumeChargeSweepImpact();
        if (ChargeState != ESupportBeamChargeState::Rush) return;

        // Rhythmic heavy boot-kick dust puffs synced 1:1 with sprint footstrikes (0.30 s armed / 0.25 s unarmed!)
        ChargeStepDustAccum += DeltaSeconds;
        if (ChargeStepDustAccum >= (bChargeUsesBeam ? 0.30f : 0.25f))
        {
            ChargeStepDustAccum = 0.f;
            const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 109.f;
            MulticastChargeCue(2, GetActorLocation() - FVector(0.f, 0.f, HalfH), -ChargeDirection);
        }

        const float Prog = FVector::DotProduct(GetActorLocation() - ChargePrevLoc, ChargeDirection);
        ChargeBlockedSeconds = (Prog < FMath::Max(1.f, Speed * DeltaSeconds * 0.08f)) ? (ChargeBlockedSeconds + DeltaSeconds) : 0.f;
        ChargePrevLoc = GetActorLocation();

        const bool bReachedEnd = (ChargeStateElapsed >= MaxTime) || (FVector::DistSquared2D(ChargeStartLoc, GetActorLocation()) >= FMath::Square(MaxDist));
        if (ChargeBlockedSeconds >= 0.14f)
        {
            bChargeImpactConsumed = true;
            MulticastChargeImpact(GetActorLocation() + ChargeDirection * 55.f, -ChargeDirection, false, bChargeUsesBeam != 0);
            SetChargeState(ESupportBeamChargeState::Recover);
        }
        else if (bReachedEnd)
        {
            bChargeImpactConsumed = true;
            SetChargeState(ESupportBeamChargeState::Recover);
        }
        return;
    }

    if (ChargeState == ESupportBeamChargeState::Recover)
    {
        if (UCharacterMovementComponent* Move = GetCharacterMovement())
            Move->StopMovementImmediately();
        const float RecDur = bChargeUsesBeam ? ArmedChargeRecoverSeconds : UnarmedChargeRecoverSeconds;
        if (ChargeStateElapsed >= RecDur)
        {
            ChargeLockedTarget.Reset();
            SetChargeState(ESupportBeamChargeState::None);
            if (State != ENurseState::Dead)
                StartStateAnimation(State == ENurseState::Chase ? WalkClip : IdleClip, true);
        }
    }
}

void ASupportBeamBrute::MoveBlockedBy(const FHitResult& Impact)
{
    Super::MoveBlockedBy(Impact);
    if (!HasAuthority() || ChargeState != ESupportBeamChargeState::Rush || bChargeImpactConsumed || State == ENurseState::Dead)
        return;
    if (GetCharacterMovement() && GetCharacterMovement()->IsWalkable(Impact))
        return;

    if (APawn* Victim = Cast<APawn>(MonsterTargeting::DamageRecipient(Impact.GetActor()));
        IsValid(Victim) && MonsterTargeting::IsLivingOpponent(Victim))
    {
        ApplyChargeImpactToVictim(Victim, FVector(Impact.ImpactPoint), ChargeDirection);
        return;
    }

    // Slammed into solid mine tunnel wall or obstacle!
    bChargeImpactConsumed = true;
    MulticastChargeImpact(FVector(Impact.ImpactPoint), FVector(Impact.ImpactNormal), false, bChargeUsesBeam != 0);
    SetChargeState(ESupportBeamChargeState::Recover);
}

void ASupportBeamBrute::MulticastChargeCue_Implementation(uint8 CueType, FVector_NetQuantize Loc, FVector_NetQuantizeNormal Dir)
{
    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    const FVector Origin(Loc);
    const FVector Normal = FVector(Dir).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
    if (CueType == 0)
    {
        // Windup charge roar + heavy boot-plant dust kick
        if (USoundBase* RoarSfx = ChargeRoarSound ? ChargeRoarSound.Get() : NurseChaseSound.Get())
            UGameplayStatics::PlaySoundAtLocation(this, RoarSfx, GetActorLocation() + FVector(0.f, 0.f, 165.f), 1.08f, FMath::FRandRange(0.95f, 1.04f), 0.f, GetCachedSoundAttenuation(2200.f));
        SpawnDebrisBurst(Origin + FVector(0.f, 0.f, 8.f), -Normal + FVector(0.f, 0.f, 0.55f), true, 8, 90.f, 210.f, 4.2f);
    }
    else if (CueType == 1)
    {
        // Launch burst (reuses BeamSweepSound timber whoosh when armed, heavy boot surge when unarmed)
        USoundBase* ArmedWhoosh = BeamSweepSound ? BeamSweepSound.Get() : BeamThrustSound.Get();
        if (USoundBase* LaunchSfx = bChargeUsesBeam ? ArmedWhoosh : HeavyStepCue.Get())
            UGameplayStatics::PlaySoundAtLocation(this, LaunchSfx, GetActorLocation(), 0.92f, FMath::FRandRange(0.96f, 1.05f), 0.f, GetCachedSoundAttenuation(1800.f));
        SpawnDebrisBurst(Origin + FVector(0.f, 0.f, 8.f), -Normal + FVector(0.f, 0.f, 0.45f), true, 12, 130.f, 280.f, 4.8f);
    }
    else
    {
        // Thunderous bull-rush footstep + dust puff during high-speed charge
        if (HeavyStepCue)
            UGameplayStatics::PlaySoundAtLocation(this, HeavyStepCue, Origin, 0.85f, FMath::FRandRange(0.94f, 1.06f), 0.f, GetCachedSoundAttenuation(1450.f));
        SpawnDebrisBurst(Origin + FVector(0.f, 0.f, 6.f), Normal + FVector(0.f, 0.f, 0.50f), true, 5, 75.f, 180.f, 3.6f);
    }
}

void ASupportBeamBrute::MulticastChargeImpact_Implementation(FVector_NetQuantize ImpactPoint, FVector_NetQuantizeNormal ImpactNormal, bool bHitActor, bool bArmedHit)
{
    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    const FVector Origin(ImpactPoint);
    const FVector Normal = FVector(ImpactNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);

    if (USoundBase* Sfx = ChargeAoeImpactSound ? ChargeAoeImpactSound.Get() : FistSlamSound.Get())
        UGameplayStatics::PlaySoundAtLocation(this, Sfx, Origin, 1.22f, bHitActor ? FMath::FRandRange(0.95f, 1.04f) : FMath::FRandRange(0.88f, 0.96f), 0.f, GetCachedSoundAttenuation(2500.f));

    // 5m (500 cm) expanding ground shockwave VFX when Charge hits a target & triggers AOE!
    if (bHitActor && ChargeAoeRadiusCM > 0.f)
    {
        FActorSpawnParameters SlamParams;
        SlamParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if (auto* AoeFX = GetWorld()->SpawnActor<ASupportBeamSlamVFX>(Origin, FRotator::ZeroRotator, SlamParams))
            AoeFX->LaunchSlam(Origin, Normal, ChargeAoeRadiusCM);
    }

    // Splinters burst radially off the timber beam (~96 cm above static ground) and tumble briskly onto the real floor!
    if (bArmedHit)
    {
        const FVector SplinterOrigin = bHitActor ? (Origin + FVector(0.f, 0.f, 96.f)) : Origin;
        SpawnDebrisBurst(SplinterOrigin, Normal, false, bHitActor ? 16 : 22, 160.f, 360.f, 5.4f);
    }
    if (SlamConcreteNiagara)
    {
        UNiagaraFunctionLibrary::SpawnSystemAtLocation(
            GetWorld(), SlamConcreteNiagara, Origin, FRotationMatrix::MakeFromZ(Normal).Rotator(),
            FVector(bHitActor ? 1.6f : 2.0f), true, true, ENCPoolMethod::AutoRelease);
    }

    // Distance-attenuated camera shake (0..1150 cm)
    for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
    {
        if (APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
        {
            const float Dist = FVector::Dist(Origin, PC->PlayerCameraManager->GetCameraLocation());
            const float Scale = FMath::Clamp(1.f - Dist / 1150.f, 0.f, 1.f);
            if (Scale > 0.05f)
                PC->PlayerCameraManager->StartCameraShake(UBellowSacCameraShake::StaticClass(), Scale * (bHitActor ? 1.25f : 0.95f));
        }
    }
}

void ASupportBeamBrute::ExecutePhase2FistSlam()
{
    if (!HasAuthority() || bMinerMeleeConsumed) return;
    bMinerMeleeConsumed = true;

    const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 109.f;
    FVector SlamOrigin = GetActorLocation() + Fwd * 98.f - FVector(0.f, 0.f, HalfH);
    FVector SlamNormal = FVector::UpVector;
    if (UWorld* World = GetWorld())
    {
        FHitResult GroundHit;
        FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(SupportBeamSlamGround), false, this);
        FCollisionObjectQueryParams StaticObjParams(ECollisionChannel::ECC_WorldStatic);
        if (World->LineTraceSingleByObjectType(GroundHit, SlamOrigin + FVector(0.f, 0.f, 110.f), SlamOrigin - FVector(0.f, 0.f, 220.f), StaticObjParams, TraceParams)
            && GroundHit.bBlockingHit && GroundHit.ImpactNormal.Z >= 0.55f)
        {
            SlamOrigin = GroundHit.ImpactPoint;
            SlamNormal = GroundHit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
        }
    }
    if (!bSlamFXTriggered)
    {
        bSlamFXTriggered = true;
        MulticastFistSlamFX(SlamOrigin, SlamNormal);
    }

    // Check ice wall first
    if (APawn* Primary = CombatTarget(); IsValid(Primary))
    {
        const float EffectiveReach = MonsterCombatTuning::AttackDistance(AttackRange) + MeleeReachGraceCM;
        if (IceWallCombat::ApplyMelee(this, Primary, EffectiveReach, AttackDamage, 0.35f))
            return;
    }

    // Wide double-fist slam arc hitting targets in front within UnarmedSlamReach + UnarmedSlamArcRadius!
    const float MaxReach = MonsterCombatTuning::AttackDistance(AttackRange) + MeleeReachGraceCM;
    bool bAnyHit = false;
    if (UWorld* World = GetWorld())
    {
        for (TActorIterator<APawn> It(World); It; ++It)
        {
            APawn* Candidate = *It;
            if (!IsValid(Candidate) || Candidate == this || !Candidate->IsPlayerControlled() || MonsterTargeting::IsDownedArtisan(Candidate))
                continue;
            const FVector Aim = VillageDefenseCombat::Aim(Candidate, GetActorLocation());
            const FVector Off = Aim - GetActorLocation();
            const float DistFromActor = Off.Size2D();
            const float DistFromSlam = FVector::Dist2D(Aim, SlamOrigin);
            const bool InReach = (DistFromActor <= MaxReach && FVector::DotProduct(Fwd, Off.GetSafeNormal2D()) >= 0.32f)
                              || (DistFromSlam <= UnarmedSlamArcRadiusCM);
            if (!InReach || FMath::Abs(Off.Z) > 125.f || !HasMeleeSight(Candidate))
                continue;
            if (ApplyMeleeDamage(Candidate) > 0.f)
                bAnyHit = true;
        }
    }
    if (!bAnyHit)
    {
        // Also allow hitting village defense barricades via primary target fallback
        if (APawn* Victim = CombatTarget(); IsValid(Victim))
        {
            if (auto* Wall = VillageDefenseCombat::Blocking(this, Victim))
            {
                const FVector Aim = VillageDefenseCombat::Aim(Wall, GetActorLocation());
                if (FVector::Dist2D(Aim, GetActorLocation()) <= MaxReach + 40.f)
                {
                    ApplyMeleeDamage(Wall);
                    bAnyHit = true;
                }
            }
        }
    }
    if (bAnyHit) ++SuccessfulHits;
}

void ASupportBeamBrute::ProcessAttackContact(float Previous, float Current)
{
    if (IsBeamBreaking() || IsCharging()) return;
    if (BeamPhase == ESupportBeamPhase::Unarmed || (BeamPhase == ESupportBeamPhase::Armed && ActiveArmedAttackStyle == 1))
        MonsterMeleeSpacing::Beat(this, CombatTarget(), Previous, Current, ContactTime, MonsterMeleeSpacing::EStep::Heavy);
    if (BeamPhase == ESupportBeamPhase::Unarmed)
    {
        if (Previous <= ContactEnd && Current >= ContactTime)
            ExecutePhase2FistSlam();
        return;
    }
    if (BeamPhase == ESupportBeamPhase::Armed && ActiveArmedAttackStyle == 1)
    {
        if (Previous <= ContactEnd && Current >= ContactTime)
            ExecutePhase1BeamSweep();
        return;
    }
    Super::ProcessAttackContact(Previous, Current);
}

void ASupportBeamBrute::ReleaseEquipmentOnDeath()
{
    // If killed while still holding intact 168 cm timber beam (Phase 1 OR mid-BeamBreak pre-snap!) -> drop with physics!
    const bool bStillHoldingIntact = (BeamPhase == ESupportBeamPhase::Armed) || (BeamPhase == ESupportBeamPhase::Breaking && !bHalvesSwapped);
    if (!bPrimaryWeaponDropped && bStillHoldingIntact && PrimaryWeaponMesh && PrimaryWeaponMesh->IsVisible())
    {
        bPrimaryWeaponDropped = true;
        ReleaseMeshPropWithPhysics(PrimaryWeaponMesh, TEXT("RightHand"), 14.0f);
    }
    // If killed mid-BeamBreak after snap but before fling -> drop both broken halves cleanly!
    else if (BeamPhase == ESupportBeamPhase::Breaking && bHalvesSwapped && !bHalvesFlung)
    {
        bHalvesFlung = true;
        bPrimaryWeaponDropped = true;
        ReleaseMeshPropWithPhysics(BrokenBeamLeftMesh, TEXT("LeftHand"), 6.8f);
        ReleaseMeshPropWithPhysics(BrokenBeamRightMesh, TEXT("RightHand"), 6.8f);
    }
}

void ASupportBeamBrute::SpawnDebrisBurst(const FVector& Origin, const FVector& NormalDir, bool bStone, int32 Count, float SpeedMin, float SpeedMax, float ScaleCm)
{
    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    FActorSpawnParameters Params;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* Burst = GetWorld()->SpawnActor<ASupportBeamDebrisBurst>(Origin, FRotator::ZeroRotator, Params))
    {
        const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 109.f;
        const float KnownFloorZ = GetActorLocation().Z - HalfH;
        UMaterialInterface* Mat = bStone
            ? MineRockMaterial.Get()
            : (SplinterWoodMaterial ? SplinterWoodMaterial.Get() : TimberWoodMaterial.Get());
        Burst->LaunchBurst(Origin, NormalDir, Mat, Count, SpeedMin, SpeedMax, ScaleCm, bStone ? 1.05f : 1.35f, bStone, KnownFloorZ);
    }
}

void ASupportBeamBrute::MulticastBeamGuardImpact_Implementation(FVector_NetQuantize ImpactPoint, FVector_NetQuantizeNormal ImpactNormal)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (BeamGuardHitSound)
    {
        UGameplayStatics::PlaySoundAtLocation(
            this, BeamGuardHitSound, FVector(ImpactPoint),
            1.0f, FMath::FRandRange(0.92f, 1.08f), 0.f, GetCachedSoundAttenuation(1650.f));
    }
    SpawnDebrisBurst(FVector(ImpactPoint), FVector(ImpactNormal), false, 10, 140.f, 340.f, 5.5f);
}

void ASupportBeamBrute::MulticastBeamBreakSnap_Implementation(FVector_NetQuantize SnapPoint)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (!bBreakSoundTriggered && BeamBreakSound)
    {
        bBreakSoundTriggered = true;
        UGameplayStatics::PlaySoundAtLocation(
            this, BeamBreakSound, FVector(SnapPoint),
            1.22f, FMath::FRandRange(0.95f, 1.04f), 0.f, GetCachedSoundAttenuation(2400.f));
    }
    SpawnDebrisBurst(FVector(SnapPoint), GetActorForwardVector() + FVector(0.f, 0.f, 0.45f), false, 32, 230.f, 580.f, 8.2f);
}

void ASupportBeamBrute::MulticastFistSlamFX_Implementation(FVector_NetQuantize SlamOrigin, FVector_NetQuantizeNormal SlamNormal)
{
    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    const FVector Origin(SlamOrigin);
    const FVector Normal = FVector(SlamNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);

    if (FistSlamSound)
    {
        UGameplayStatics::PlaySoundAtLocation(
            this, FistSlamSound, Origin,
            1.22f, FMath::FRandRange(0.93f, 1.05f), 0.f, GetCachedSoundAttenuation(2400.f));
    }

    // 1) Multi-layer custom Ground-Slam VFX (radiating cracked crater decal + expanding shockwave ring +
    //    28 bouncing dark mine-slate rock chunks + 18 billowing camera-facing mine-dust plumes!)
    FActorSpawnParameters Params;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* SlamFX = GetWorld()->SpawnActor<ASupportBeamSlamVFX>(Origin, FRotator::ZeroRotator, Params))
        SlamFX->LaunchSlam(Origin, Normal, UnarmedSlamArcRadiusCM);

    // 2) Pooled world surface-aware impact wave & ground dust via UFPSImpactFXSubsystem
    if (auto* ImpactFX = GetWorld()->GetSubsystem<UFPSImpactFXSubsystem>())
    {
        FHitResult SurfaceHit;
        SurfaceHit.bBlockingHit = true;
        SurfaceHit.ImpactPoint = Origin;
        SurfaceHit.Location = Origin;
        SurfaceHit.ImpactNormal = Normal;
        SurfaceHit.Normal = Normal;
        UCameraComponent* ViewCam = nullptr;
        if (const APawn* Viewer = UGameplayStatics::GetPlayerPawn(this, 0))
            ViewCam = Viewer->FindComponentByClass<UCameraComponent>();
        if (ViewCam)
            ImpactFX->SpawnPounceLanding(SurfaceHit, GetActorForwardVector(), UnarmedSlamArcRadiusCM * 1.15f, 360.f, ViewCam, this, false);
    }

    // 3) Crisp high-speed pulverized stone grit burst via Niagara NS_Impact_Concrete (if loaded)
    if (SlamConcreteNiagara)
    {
        const FRotator UpRot = FRotationMatrix::MakeFromZ(Normal).Rotator();
        UNiagaraFunctionLibrary::SpawnSystemAtLocation(
            GetWorld(), SlamConcreteNiagara, Origin + Normal * 6.f, UpRot,
            FVector(2.1f), true, true, ENCPoolMethod::AutoRelease);
    }

    // 4) Heavy distance-attenuated camera shake for nearby players (0..1300 cm)
    for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
    {
        if (APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
        {
            const float Dist = FVector::Dist(PC->PlayerCameraManager->GetCameraLocation(), Origin);
            if (Dist < 1300.f)
            {
                const float Falloff = FMath::Pow(1.f - Dist / 1300.f, 1.35f);
                PC->PlayerCameraManager->StartCameraShake(UBellowSacCameraShake::StaticClass(), 1.18f * Falloff);
            }
        }
    }
}
