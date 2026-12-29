#include "CrystalCorruptedMiner.h"
#include "MonsterCharacterMovementComponent.h"
#include "BlueCrystalResearcherAttacks.h"
#include "FatZombieAnimInstance.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterTargeting.h"
#include "SecurityHatComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/MagicOcclusion.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"

namespace CrystalMinerPaths
{
    constexpr const TCHAR* PlaneMesh = TEXT("/Engine/BasicShapes/Plane.Plane");
    constexpr const TCHAR* MeshPath = TEXT("/Game/Monsters/MineZombies/CrystalCorruptedMiner/Meshes/SK_CrystalCorruptedMiner.SK_CrystalCorruptedMiner");
    constexpr const TCHAR* ChantAnimPath = TEXT("/Game/Monsters/MineZombies/CrystalCorruptedMiner/Animations/A_CrystalMiner_Chant.A_CrystalMiner_Chant");
    constexpr const TCHAR* BurstAnimPath = TEXT("/Game/Monsters/MineZombies/CrystalCorruptedMiner/Animations/A_CrystalMiner_CrystalBurst.A_CrystalMiner_CrystalBurst");
    constexpr const TCHAR* FrenzyAnimPath = TEXT("/Game/Monsters/MineZombies/CrystalCorruptedMiner/Animations/A_CrystalMiner_FrenziedCharge.A_CrystalMiner_FrenziedCharge");
    constexpr const TCHAR* WallMineAnimPath = TEXT("/Game/Monsters/MineZombies/CrystalCorruptedMiner/Animations/A_CrystalMiner_WallMineLoop.A_CrystalMiner_WallMineLoop");
    constexpr const TCHAR* ChantWaveMatPath = TEXT("/Game/Monsters/MineZombies/CrystalCorruptedMiner/VFX/M_CrystalChantWave.M_CrystalChantWave");
    constexpr const TCHAR* ChantMoteMatPath = TEXT("/Game/Monsters/MineZombies/CrystalCorruptedMiner/VFX/M_CrystalChantMote.M_CrystalChantMote");
    constexpr const TCHAR* WarningZoneMatPath = TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_ExplosiveWarningZone.M_ExplosiveWarningZone");
    constexpr const TCHAR* ChantSfxPath = TEXT("/Game/Monsters/ForemanZombie/Audio/S_ForemanZombie_Howl.S_ForemanZombie_Howl");
    constexpr const TCHAR* BurstSfxPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse.S_CrystalResearcher_ResonancePulse");
    constexpr const TCHAR* HostRockMatPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_HostRock.MI_CrystalResearcher_HostRock");
    constexpr const TCHAR* CrystalMatPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_Crystal.MI_CrystalResearcher_Crystal");

    static FQuat GroundAlignedQuat(const FVector& Normal)
    {
        const FVector Up = Normal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
        return FQuat::FindBetweenNormals(FVector::UpVector, Up);
    }
}

// ============================================================================
// 1. ACrystalChantWaveVFX — Dual-Layer Sonic Chant Wave (Ground + Throat Vocal Ring + 24 Crystalline Motes)
// ============================================================================
ACrystalChantWaveVFX::ACrystalChantWaveVFX()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = false;
    SetActorEnableCollision(false);

    Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(Root);

    auto ConfigureVFXComp = [](UPrimitiveComponent* Comp, float CullCM, int32 SortPriority)
    {
        Comp->SetMobility(EComponentMobility::Movable);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetCastShadow(false);
        Comp->bReceivesDecals = false;
        Comp->SetCanEverAffectNavigation(false);
        Comp->bAffectDistanceFieldLighting = false;
        Comp->bVisibleInRayTracing = false;
        Comp->SetCullDistance(CullCM);
        Comp->SetTranslucentSortPriority(SortPriority);
    };

    WavePlane = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WavePlane"));
    WavePlane->SetupAttachment(Root);
    ConfigureVFXComp(WavePlane, 6000.f, 3);

    VocalPlane = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("VocalPlane"));
    VocalPlane->SetupAttachment(Root);
    ConfigureVFXComp(VocalPlane, 5500.f, 4);

    CrystalMotes = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("CrystalMotes"));
    CrystalMotes->SetupAttachment(Root);
    ConfigureVFXComp(CrystalMotes, 5200.f, 5);
    CrystalMotes->SetNumCustomDataFloats(3);
}

void ACrystalChantWaveVFX::EnsureVisualsBuilt()
{
    UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, CrystalMinerPaths::PlaneMesh);
    if (Plane)
    {
        if (WavePlane && !WavePlane->GetStaticMesh()) WavePlane->SetStaticMesh(Plane);
        if (VocalPlane && !VocalPlane->GetStaticMesh()) VocalPlane->SetStaticMesh(Plane);
        if (CrystalMotes && !CrystalMotes->GetStaticMesh()) CrystalMotes->SetStaticMesh(Plane);
    }

    if (UMaterialInterface* WaveBase = LoadObject<UMaterialInterface>(nullptr, CrystalMinerPaths::ChantWaveMatPath))
    {
        if (WavePlane && !WaveMID)
        {
            WaveMID = UMaterialInstanceDynamic::Create(WaveBase, this);
            WavePlane->SetMaterial(0, WaveMID);
            WaveMID->SetScalarParameterValue(TEXT("OpacityScale"), 0.50f);
            WaveMID->SetScalarParameterValue(TEXT("BreakupStrength"), 1.0f);
            WaveMID->SetScalarParameterValue(TEXT("TelegraphMode"), 0.f);
        }
        if (VocalPlane && !VocalMID)
        {
            VocalMID = UMaterialInstanceDynamic::Create(WaveBase, this);
            VocalPlane->SetMaterial(0, VocalMID);
            VocalMID->SetScalarParameterValue(TEXT("OpacityScale"), 0.18f);
            VocalMID->SetScalarParameterValue(TEXT("BreakupStrength"), 1.65f);
            VocalMID->SetScalarParameterValue(TEXT("TelegraphMode"), 0.f);
        }
    }

    if (CrystalMotes && !CrystalMotes->GetMaterial(0))
    {
        if (UMaterialInterface* MoteMat = LoadObject<UMaterialInterface>(nullptr, CrystalMinerPaths::ChantMoteMatPath))
        {
            CrystalMotes->SetMaterial(0, MoteMat);
        }
    }
}

void ACrystalChantWaveVFX::BuildMoteSeeds(uint32 SeedVal)
{
    constexpr int32 ThroatCount = 8;
    constexpr int32 WaveCount = 24;
    constexpr int32 Total = ThroatCount + WaveCount;
    Motes.Reset(Total);
    MoteTransforms.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), Total);

    FRandomStream Rng(int32(SeedVal ? SeedVal : 4729u));
    // 8 delicate singing crystal flecks drifting outward & upward from his crystal-choked throat/eye sockets
    for (int32 I = 0; I < ThroatCount; ++I)
    {
        FChantMote& M = Motes.AddDefaulted_GetRef();
        M.Delay = float(I) * 0.038f + Rng.FRandRange(0.f, 0.03f);
        M.Lifetime = Rng.FRandRange(0.70f, 1.02f);
        M.Angle = float(I) * 0.7854f + Rng.FRandRange(-0.24f, 0.24f);
        M.SwirlRate = Rng.FRandRange(0.55f, 1.25f) * ((I & 1) ? 1.f : -1.f);
        M.RadiusFrac = Rng.FRandRange(0.18f, 0.44f);
        M.BaseZ = Rng.FRandRange(112.f, 134.f);
        M.RiseHeight = Rng.FRandRange(44.f, 84.f);
        M.SizeStart = Rng.FRandRange(5.0f, 8.2f);
        M.SizeEnd = Rng.FRandRange(8.0f, 12.2f);
        M.PeakAlpha = Rng.FRandRange(0.45f, 0.72f);
        M.HueMix = Rng.FRandRange(0.05f, 0.85f);
        M.TwinkleOffset = Rng.FRand();
        M.bThroatMote = true;
    }
    // 24 fine shimmering blue-white crystalline vocal dust flecks carried upward by the expanding shockwave crest
    for (int32 I = 0; I < WaveCount; ++I)
    {
        FChantMote& M = Motes.AddDefaulted_GetRef();
        const float Frac = float(I) / float(WaveCount);
        M.Delay = Frac * 0.24f + Rng.FRandRange(0.f, 0.05f);
        M.Lifetime = Rng.FRandRange(0.78f, 1.15f);
        M.Angle = float(I) * 2.399963f + Rng.FRandRange(-0.20f, 0.20f);
        M.SwirlRate = Rng.FRandRange(0.26f, 0.72f) * ((I & 1) ? 1.f : -1.f);
        M.RadiusFrac = Rng.FRandRange(0.54f, 0.86f);
        M.BaseZ = Rng.FRandRange(10.f, 26.f);
        M.RiseHeight = Rng.FRandRange(68.f, 148.f);
        M.SizeStart = Rng.FRandRange(5.5f, 9.0f);
        M.SizeEnd = Rng.FRandRange(9.0f, 14.0f);
        M.PeakAlpha = Rng.FRandRange(0.42f, 0.70f);
        M.HueMix = Rng.FRandRange(0.0f, 0.90f);
        M.TwinkleOffset = Rng.FRand();
        M.bThroatMote = false;
    }

    if (CrystalMotes)
    {
        CrystalMotes->ClearInstances();
        CrystalMotes->PreAllocateInstancesMemory(Total);
        CrystalMotes->AddInstances(MoteTransforms, false, false, false);
    }
}

FVector ACrystalChantWaveVFX::ResolveActiveCameraLocation() const
{
    if (const UWorld* World = GetWorld())
    {
        for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
        {
            if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController())
            {
                FVector ViewLoc;
                FRotator ViewRot;
                PC->GetPlayerViewPoint(ViewLoc, ViewRot);
                return ViewLoc;
            }
        }
        if (const APlayerController* PC = World->GetFirstPlayerController())
        {
            FVector ViewLoc;
            FRotator ViewRot;
            PC->GetPlayerViewPoint(ViewLoc, ViewRot);
            return ViewLoc;
        }
    }
    return GetActorLocation() + FVector(380.f, -240.f, 190.f);
}

void ACrystalChantWaveVFX::EvaluateVisuals(float CurrentElapsed, const FVector& CameraWorldLocation)
{
    // 1) Primary Ground Sonic Shockwave (50% translucent, feathered 21% edge + Scheme C angular arc fragmentation)
    const float P = FMath::Clamp(CurrentElapsed / FMath::Max(0.1f, Duration), 0.f, 1.f);
    const float Eased = 1.f - FMath::Pow(1.f - P, 2.25f);
    const float CurR = FMath::Lerp(StartRadius, EndRadius, Eased);
    if (WavePlane)
    {
        const float S = CurR / 50.f;
        WavePlane->SetRelativeScale3D(FVector(S, S, 1.f));
        WavePlane->SetVisibility(P < 0.995f);
    }
    if (WaveMID)
    {
        WaveMID->SetScalarParameterValue(TEXT("Progress"), P);
        WaveMID->SetScalarParameterValue(TEXT("WaveTime"), CurrentElapsed);
        WaveMID->SetScalarParameterValue(TEXT("OpacityScale"), 0.50f);
        WaveMID->SetScalarParameterValue(TEXT("BreakupStrength"), 1.0f);
        WaveMID->SetScalarParameterValue(TEXT("TelegraphMode"), 0.f);
    }

    // 2) Scheme A — Throat / Skyward Vocal-Source Aerial Wave Ring (whisper-thin 18% translucent ripple right at arched throat Z=114->136 cm)
    const float VocalDur = FMath::Max(0.25f, Duration * 0.76f);
    const float PV = FMath::Clamp(CurrentElapsed / VocalDur, 0.f, 1.f);
    const float EasedV = 1.f - FMath::Pow(1.f - PV, 2.0f);
    const float VocalR = FMath::Lerp(32.f, FMath::Min(260.f, EndRadius * 0.32f), EasedV);
    if (VocalPlane)
    {
        const float SV = VocalR / 50.f;
        VocalPlane->SetRelativeLocationAndRotation(
            FVector(0.f, 0.f, 114.f + 22.f * EasedV),
            FRotator(-6.0f, CurrentElapsed * 24.f, 5.0f));
        VocalPlane->SetRelativeScale3D(FVector(SV, SV, 1.f));
        VocalPlane->SetVisibility(PV < 0.995f);
    }
    if (VocalMID)
    {
        VocalMID->SetScalarParameterValue(TEXT("Progress"), PV);
        VocalMID->SetScalarParameterValue(TEXT("WaveTime"), CurrentElapsed * 1.25f);
        VocalMID->SetScalarParameterValue(TEXT("OpacityScale"), 0.18f);
        VocalMID->SetScalarParameterValue(TEXT("BreakupStrength"), 1.65f);
        VocalMID->SetScalarParameterValue(TEXT("TelegraphMode"), 0.f);
    }

    // 3) Scheme A — 24 Rising Blue-White Crystalline Sonic Motes (single-draw-call ISM billboards facing active camera!)
    if (!CrystalMotes || Motes.IsEmpty()) return;
    const FTransform InvActor = GetActorTransform().Inverse();
    const FVector LocalCam = InvActor.TransformPosition(CameraWorldLocation);
    const int32 Count = Motes.Num();
    for (int32 I = 0; I < Count; ++I)
    {
        const FChantMote& M = Motes[I];
        const float LocalAge = CurrentElapsed - M.Delay;
        if (LocalAge < 0.f || LocalAge >= M.Lifetime)
        {
            MoteTransforms[I] = FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
            CrystalMotes->SetCustomDataValue(I, 0, 0.f, false);
            continue;
        }
        const float Life = FMath::Clamp(LocalAge / FMath::Max(0.1f, M.Lifetime), 0.f, 1.f);
        const float CurAng = M.Angle + M.SwirlRate * LocalAge;
        const float Rad = M.bThroatMote
            ? FMath::Lerp(24.f, 165.f * M.RadiusFrac * 2.2f, FMath::Sqrt(Life))
            : FMath::Lerp(StartRadius * 0.9f, CurR * M.RadiusFrac, FMath::Pow(Life, 0.65f));
        const float Z = M.BaseZ + M.RiseHeight * FMath::Pow(Life, 0.78f);
        const FVector LocalPos(FMath::Cos(CurAng) * Rad, FMath::Sin(CurAng) * Rad, Z);

        const FVector ToCam = (LocalCam - LocalPos).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
        FVector Right = FVector::CrossProduct(FVector::UpVector, ToCam);
        if (Right.SizeSquared() < 1e-4f) Right = FVector::RightVector;
        Right.Normalize();
        const FQuat BillQ = FRotationMatrix::MakeFromXZ(Right, ToCam).ToQuat();

        const float Size = FMath::Lerp(M.SizeStart, M.SizeEnd, FMath::Sqrt(Life));
        const float Scale = Size / 100.f;
        const float AlphaEnv = FMath::SmoothStep(0.f, 0.16f, Life) * (1.f - FMath::SmoothStep(0.55f, 1.f, Life));

        MoteTransforms[I] = FTransform(BillQ, LocalPos, FVector(Scale, Scale, 1.f));
        CrystalMotes->SetCustomDataValue(I, 0, M.PeakAlpha * AlphaEnv, false);
        CrystalMotes->SetCustomDataValue(I, 1, M.HueMix, false);
        CrystalMotes->SetCustomDataValue(I, 2, M.TwinkleOffset + CurrentElapsed * 1.45f, false);
    }
    CrystalMotes->BatchUpdateInstancesTransforms(0, MoteTransforms, false, true, true);
}

void ACrystalChantWaveVFX::InitializeWave(const FVector& GroundLocation, const FVector& GroundNormal, float MaxRadiusCM, float DurationSeconds)
{
    if (GetNetMode() == NM_DedicatedServer)
    {
        Destroy();
        return;
    }
    EnsureVisualsBuilt();
    Duration = FMath::Max(0.25f, DurationSeconds);
    TotalLifetime = Duration + 0.25f;
    StartRadius = 75.f;
    EndRadius = FMath::Max(200.f, MaxRadiusCM);
    Elapsed = 0.f;
    bPreviewLocked = false;

    const FVector Up = GroundNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    SetActorLocationAndRotation(GroundLocation + Up * 5.5f, CrystalMinerPaths::GroundAlignedQuat(Up));

    const uint32 Seed = GetTypeHash(FIntVector(FMath::RoundToInt(GroundLocation.X), FMath::RoundToInt(GroundLocation.Y), FMath::RoundToInt(GetWorld() ? GetWorld()->GetTimeSeconds() * 100.f : 1.f)));
    BuildMoteSeeds(Seed);
    EvaluateVisuals(0.f, ResolveActiveCameraLocation());
    SetLifeSpan(TotalLifetime + 0.15f);
}

void ACrystalChantWaveVFX::SetPreviewProgress(float Progress01, float MaxRadiusCM, FVector CameraWorldLocation)
{
    EnsureVisualsBuilt();
    bPreviewLocked = true;
    SetLifeSpan(0.f);
    SetActorTickEnabled(false);
    Duration = 1.15f;
    TotalLifetime = 1.40f;
    EndRadius = FMath::Max(200.f, MaxRadiusCM);
    const float P = FMath::Clamp(Progress01, 0.f, 1.f);
    if (Motes.IsEmpty())
    {
        BuildMoteSeeds(4729u);
    }
    const FVector CamLoc = CameraWorldLocation.IsNearlyZero() ? ResolveActiveCameraLocation() : CameraWorldLocation;
    EvaluateVisuals(P * Duration, CamLoc);
}

void ACrystalChantWaveVFX::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (bPreviewLocked) return;
    Elapsed += DeltaSeconds;
    if (Elapsed >= TotalLifetime)
    {
        Destroy();
        return;
    }
    const FVector CamLoc = ResolveActiveCameraLocation();
    if (FVector::DistSquared(CamLoc, GetActorLocation()) > FMath::Square(5800.f))
    {
        return;
    }
    EvaluateVisuals(Elapsed, CamLoc);
}

// ============================================================================
// 2. ACrystalCorruptedMiner — Lv7 Red-Event Boss Monster
// ============================================================================
ACrystalCorruptedMiner::ACrystalCorruptedMiner(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
    Tags.Remove(TEXT("MinerZombie"));
    Tags.Add(TEXT("CrystalCorruptedMiner"));

    // Mine-family safety hard-hat passive: wears SM_MinerHelmet (lampless / broken lamp so glowing sapphire crystal eyes pop under the brim);
    // first headshot blocks 100% damage, knocks the physical helmet onto the ground, plays steel clang, and shrinks capsule 31x91.5 -> 31x89.0!
    GetCapsuleComponent()->InitCapsuleSize(31.f, 91.5f);
    BareSkullCapsuleRadius = 31.f;
    BareSkullCapsuleHalfHeight = 89.f;
    bHelmetBlocksFirstHeadshot = true;

    Level = 7;
    Rank = EMonsterRank::Boss;
    MaxHealth = Health = 1480.f;
    AttackDamage = 28.f;
    // Calibrated 1:1 to A_MinerZombie_Walk/_B/_C measured stance-foot velocity (131-142 cm/s -> 136 cm/s) for zero moonwalking!
    WalkSpeed = 248.f;
    AnimationWalkSpeed = 136.f;
    AggroRadius = 2100.f;
    LeashRadius = 4000.f;
    AttackRange = MonsterCombatTuning::LongMeleeRange;
    ContactTime = 0.54f;
    ContactEnd = 0.74f;
    SwingSoundTime = 0.38f;
    RecoveryTime = 0.72f;
    ExperienceReward = 820;

    if (GetCharacterMovement())
    {
        GetCharacterMovement()->RotationRate = FRotator(0.f, 480.f, 0.f);
    }

    // Ground warning ring for Crystal Burst anti-melee radial pulse (client-only, zero dedicated server overhead)
    BurstWarningRing = CreateDefaultSubobject<UDynamicMeshComponent>(TEXT("BurstWarningRing"));
    BurstWarningRing->SetupAttachment(RootComponent);
    BurstWarningRing->SetAbsolute(true, true, true);
    BurstWarningRing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BurstWarningRing->SetGenerateOverlapEvents(false);
    BurstWarningRing->SetCanEverAffectNavigation(false);
    BurstWarningRing->SetCastShadow(false);
    BurstWarningRing->bReceivesDecals = false;
    BurstWarningRing->SetVisibleInRayTracing(false);
    BurstWarningRing->bAffectDistanceFieldLighting = false;
    BurstWarningRing->SetCullDistance(5500.f);
    BurstWarningRing->SetVisibility(false);

    // Scheme D: 0.35s soft sapphire inward-contracting pre-chant charge-up telegraph halo (client-only, zero dedicated server overhead)
    ChantTelegraphRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ChantTelegraphRing"));
    ChantTelegraphRing->SetupAttachment(RootComponent);
    ChantTelegraphRing->SetAbsolute(true, true, true);
    ChantTelegraphRing->SetMobility(EComponentMobility::Movable);
    ChantTelegraphRing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ChantTelegraphRing->SetGenerateOverlapEvents(false);
    ChantTelegraphRing->SetCanEverAffectNavigation(false);
    ChantTelegraphRing->SetCastShadow(false);
    ChantTelegraphRing->bReceivesDecals = false;
    ChantTelegraphRing->SetVisibleInRayTracing(false);
    ChantTelegraphRing->bAffectDistanceFieldLighting = false;
    ChantTelegraphRing->SetCullDistance(5500.f);
    ChantTelegraphRing->SetTranslucentSortPriority(2);
    ChantTelegraphRing->SetVisibility(false);

    ConfigureEquipmentLights();
}

void ACrystalCorruptedMiner::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    AMinerZombie::GatherAssetPaths(Out, bIncludeVisuals);
    Out.AddUnique(FSoftObjectPath(CrystalMinerPaths::MeshPath));
    Out.AddUnique(FSoftObjectPath(CrystalMinerPaths::ChantAnimPath));
    Out.AddUnique(FSoftObjectPath(CrystalMinerPaths::BurstAnimPath));
    Out.AddUnique(FSoftObjectPath(CrystalMinerPaths::WallMineAnimPath));
    // Optional Colab FrenziedCharge clip (added once user selects Colab variant)
    if (FPackageName::DoesPackageExist(TEXT("/Game/Monsters/MineZombies/CrystalCorruptedMiner/Animations/A_CrystalMiner_FrenziedCharge")))
    {
        Out.AddUnique(FSoftObjectPath(CrystalMinerPaths::FrenzyAnimPath));
    }
    if (bIncludeVisuals)
    {
        Out.AddUnique(FSoftObjectPath(CrystalMinerPaths::ChantWaveMatPath));
        Out.AddUnique(FSoftObjectPath(CrystalMinerPaths::ChantMoteMatPath));
        Out.AddUnique(FSoftObjectPath(CrystalMinerPaths::WarningZoneMatPath));
        Out.AddUnique(FSoftObjectPath(CrystalMinerPaths::HostRockMatPath));
        Out.AddUnique(FSoftObjectPath(CrystalMinerPaths::CrystalMatPath));
        Out.AddUnique(FSoftObjectPath(CrystalMinerPaths::ChantSfxPath));
        Out.AddUnique(FSoftObjectPath(CrystalMinerPaths::BurstSfxPath));
    }
}

void ACrystalCorruptedMiner::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ACrystalCorruptedMiner, ActionCue);
}

void ACrystalCorruptedMiner::EnsureAssetsLoaded()
{
    // Load our dedicated crystal-corrupted 55-bone mesh BEFORE parent falls back to plain SK_MinerZombie_Base!
    if (!VisualMesh)
    {
        VisualMesh = LoadObject<USkeletalMesh>(nullptr, CrystalMinerPaths::MeshPath);
    }
    Super::EnsureAssetsLoaded();

    if (!ChantClip)
    {
        ChantClip = LoadObject<UAnimSequence>(nullptr, CrystalMinerPaths::ChantAnimPath);
    }
    if (!CrystalBurstClip)
    {
        CrystalBurstClip = LoadObject<UAnimSequence>(nullptr, CrystalMinerPaths::BurstAnimPath);
    }
    if (!FrenziedChargeClip && FPackageName::DoesPackageExist(TEXT("/Game/Monsters/MineZombies/CrystalCorruptedMiner/Animations/A_CrystalMiner_FrenziedCharge")))
    {
        FrenziedChargeClip = LoadObject<UAnimSequence>(nullptr, CrystalMinerPaths::FrenzyAnimPath);
    }

    if (GetNetMode() != NM_DedicatedServer)
    {
        if (!ChantSound)
        {
            ChantSound = LoadObject<USoundBase>(nullptr, CrystalMinerPaths::ChantSfxPath);
        }
        if (!CrystalBurstSound)
        {
            CrystalBurstSound = LoadObject<USoundBase>(nullptr, CrystalMinerPaths::BurstSfxPath);
        }
    }

    // Keep standard SM_MinerHelmet active for the 1-headshot block & physical knock-off passive; only headlamp stays off!
    if (MinerHelmet)
    {
        MinerHelmet->bEnableHelmetHitbox = true;
        MinerHelmet->SyncHelmetCollision();
    }
    ConfigureEquipmentLights();
}

void ACrystalCorruptedMiner::AlignVisual()
{
    Super::AlignVisual();
    // Preserve all 5 material slots authored on SK_CrystalCorruptedMiner (Body, Head, Hand, HostRock, Crystal)!
}

void ACrystalCorruptedMiner::AttachEquipment()
{
    Super::AttachEquipment();
    if (MinerHelmet)
    {
        MinerHelmet->bEnableHelmetHitbox = true;
        const bool bIntact = !MinerHelmet->IsDropped();
        MinerHelmet->SetVisibility(bIntact, false);
        MinerHelmet->SetHiddenInGame(!bIntact, false);
        MinerHelmet->SyncHelmetCollision();
    }
    ConfigureEquipmentLights();
}

void ACrystalCorruptedMiner::ConfigureEquipmentLights()
{
    if (HeadlampLight)
    {
        HeadlampLight->SetIntensity(0.f);
        HeadlampLight->SetVisibility(false);
        HeadlampLight->SetHiddenInGame(true);
        HeadlampLight->SetCastShadows(false);
    }
}

void ACrystalCorruptedMiner::UpdateEquipmentVisuals(float DeltaSeconds)
{
    // Strictly keep HeadlampLight off (dead/corrupted lamp -> zero dynamic monster light & glowing crystal eyes pop beneath the hard-hat brim).
    if (HeadlampLight && HeadlampLight->IsVisible())
    {
        HeadlampLight->SetVisibility(false);
    }
}

void ACrystalCorruptedMiner::OnHelmetDetachedStateChanged(bool bDetached)
{
    Super::OnHelmetDetachedStateChanged(bDetached);
    if (HeadlampLight)
    {
        HeadlampLight->SetVisibility(false);
        HeadlampLight->SetHiddenInGame(true);
    }
}

void ACrystalCorruptedMiner::BeginPlay()
{
    Super::BeginPlay();
    if (HasAuthority() && GetWorld())
    {
        const double Now = GetWorld()->GetTimeSeconds();
        // Brief opening stagger so Boss opens with an aggressive basic or charge before unleashing AoE skills
        NextChantAt = Now + 4.0;
        NextBurstAt = Now + 7.5;
        NextFrenzyAt = Now + 5.5;
    }
}

void ACrystalCorruptedMiner::EndPlay(const EEndPlayReason::Type Reason)
{
    HideBurstWarningRing();
    HideChantTelegraphRing();
    Super::EndPlay(Reason);
}

void ACrystalCorruptedMiner::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    if (State != ENurseState::Attack)
    {
        HideChantTelegraphRing();
    }

    // Smoothly blend back into Idle breathing right when Attack finishes into ENurseState::Recovery on Listen-Host/Standalone
    // (ANurseZombie::Tick assigns State=Recovery without calling SetState; remote clients already blend via OnRep_State -> SetState).
    if (HasAuthority() && State == ENurseState::Recovery)
    {
        if (!bRecoveryIdleBlended)
        {
            bRecoveryIdleBlended = true;
            if (IdleClip)
            {
                StartStateAnimation(IdleClip, true);
            }
        }
    }
    else
    {
        bRecoveryIdleBlended = false;
    }

    auto RestoreChargeWalkSpeed = [this]()
    {
        if (bFrenzySpeedOverrideActive)
        {
            bFrenzySpeedOverrideActive = false;
            if (UCharacterMovementComponent* Move = GetCharacterMovement())
            {
                Move->MaxWalkSpeed = WalkSpeed;
            }
        }
    };

    // Authority-driven Context-Steered Ground Charge during Special 3 「狂暴挥击」!
    // Uses UCharacterMovementComponent (PhysWalking / MoveAlongFloor + 40 cm stairs + cave slopes + bCanWalkOffLedges=false)
    // paired with MonsterContextSteering (12-ray pillar/wall avoidance + ORCA ally separation) and 1:1 stride-matched
    // FrenzyChargeSpeedCM (245 cm/s) with close-range braking -> ZERO moonwalking, ZERO wall-grinding, smooth client velocity!
    if (HasAuthority() && State == ENurseState::Attack && ActiveActionType == ECrystalMinerActionType::FrenziedCharge)
    {
        const float ChargeStart = 0.22f;
        const float RampInEnd = 0.38f;
        const float BrakeStart = FMath::Max(RampInEnd + 0.4f, ActiveClipDuration - 0.68f);
        const float ChargeEnd = FMath::Max(BrakeStart + 0.15f, ActiveClipDuration - 0.36f);
        UCharacterMovementComponent* Move = GetCharacterMovement();
        if (Move && Move->IsMovingOnGround() && ActiveAttackTime >= ChargeStart && ActiveAttackTime <= ChargeEnd && GetWorld())
        {
            const double Now = GetWorld()->GetTimeSeconds();
            APawn* Victim = CombatTarget();
            FVector DesiredDir = GetActorForwardVector().GetSafeNormal2D();
            float CloseBrakeAlpha = 1.f;
            if (IsValid(Victim))
            {
                const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
                const FVector ToTarget = Aim - GetActorLocation();
                const float Dist2D = ToTarget.Size2D();
                if (Dist2D > 8.f)
                {
                    DesiredDir = ToTarget.GetSafeNormal2D();
                }
                // Smoothly brake forward surge inside close cleave range so Boss never grinds/moonwalks against player's capsule!
                CloseBrakeAlpha = FMath::Clamp((Dist2D - 82.f) / 36.f, 0.f, 1.f);
            }

            float EnvAlpha = 1.f;
            if (ActiveAttackTime < RampInEnd)
            {
                EnvAlpha = FMath::SmoothStep(ChargeStart, RampInEnd, ActiveAttackTime);
            }
            else if (ActiveAttackTime > BrakeStart)
            {
                EnvAlpha = 1.f - FMath::SmoothStep(BrakeStart, ChargeEnd, ActiveAttackTime);
            }

            const float FinalAlpha = EnvAlpha * CloseBrakeAlpha;
            FVector SteerDir = FVector::ZeroVector;
            if (FinalAlpha > 0.04f && !DesiredDir.IsNearlyZero())
            {
                SteerDir = MonsterContextSteering::ComputeGroundSteeringDir(
                    this, DesiredDir, Victim, FrenzySteerMemory, Now, 135.f, /*bCheckCliffs=*/true, /*bApplyCrowdSeparation=*/true);
            }

            if (!SteerDir.IsNearlyZero() && FinalAlpha > 0.04f)
            {
                Move->MaxWalkSpeed = FMath::Max(55.f, FrenzyChargeSpeedCM * FinalAlpha);
                bFrenzySpeedOverrideActive = true;
                UMonsterCharacterMovementComponent::GuardTravel(this, .16f);
                AddMovementInput(SteerDir, 1.f);
                const FRotator DesiredRot(0.f, SteerDir.Rotation().Yaw, 0.f);
                SetActorRotation(FMath::RInterpConstantTo(GetActorRotation(), DesiredRot, DeltaSeconds, 240.f));
            }
            else
            {
                RestoreChargeWalkSpeed();
                if (!DesiredDir.IsNearlyZero())
                {
                    const FRotator DesiredRot(0.f, DesiredDir.Rotation().Yaw, 0.f);
                    SetActorRotation(FMath::RInterpConstantTo(GetActorRotation(), DesiredRot, DeltaSeconds, 240.f));
                }
            }
        }
        else
        {
            RestoreChargeWalkSpeed();
        }
    }
    else
    {
        RestoreChargeWalkSpeed();
    }
}

bool ACrystalCorruptedMiner::CanCastChant(APawn* Victim) const
{
    if (!IsValid(Victim) || !GetWorld() || !ChantClip) return false;
    if (GetWorld()->GetTimeSeconds() < NextChantAt) return false;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float Dist2D = FVector::Dist2D(Aim, GetActorLocation());
    return Dist2D <= ChantRadiusCM * 0.96f && FMath::Abs(Aim.Z - GetActorLocation().Z) < 190.f && HasMeleeSight(Victim);
}

bool ACrystalCorruptedMiner::CanCastCrystalBurst(APawn* Victim) const
{
    if (!IsValid(Victim) || !GetWorld() || !CrystalBurstClip) return false;
    if (GetWorld()->GetTimeSeconds() < NextBurstAt) return false;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float Dist2D = FVector::Dist2D(Aim, GetActorLocation());
    return Dist2D <= BurstRadiusCM * 0.98f && FMath::Abs(Aim.Z - GetActorLocation().Z) < 170.f && HasMeleeSight(Victim);
}

bool ACrystalCorruptedMiner::CanCastFrenziedCharge(APawn* Victim) const
{
    if (!IsValid(Victim) || !GetWorld()) return false;
    if (GetWorld()->GetTimeSeconds() < NextFrenzyAt) return false;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float Dist2D = FVector::Dist2D(Aim, GetActorLocation());
    return Dist2D >= FrenzyMinTriggerRangeCM && Dist2D <= FrenzyMaxTriggerRangeCM
        && FMath::Abs(Aim.Z - GetActorLocation().Z) < 160.f
        && HasMeleeSight(Victim);
}

bool ACrystalCorruptedMiner::CanBasicPickaxeSwing(APawn* Victim) const
{
    return Super::CanMinerAttackTarget(Victim);
}

bool ACrystalCorruptedMiner::CanCrystalMinerAttackTarget(APawn* Victim) const
{
    if (State == ENurseState::Dead || State == ENurseState::Attack || State == ENurseState::Stagger || !AttackCooldownReady())
    {
        return false;
    }
    return CanCastCrystalBurst(Victim)
        || CanCastFrenziedCharge(Victim)
        || CanCastChant(Victim)
        || CanBasicPickaxeSwing(Victim);
}

float ACrystalCorruptedMiner::CrystalMinerStoppingRange() const
{
    if (APawn* TargetPawn = CombatTarget(); IsValid(TargetPawn) && !HasMeleeSight(TargetPawn))
    {
        // Stay outside capsule-sum (~65-73 cm) while stepping around pillars so Boss never grinds against the player's capsule!
        return 95.f;
    }
    const float BaseDist = MonsterCombatTuning::AttackDistance(AttackRange);
    // Invariant:
    //   - Ready to attack (Cooldown <= 0): Stop = BaseDist - 45 (240 cm) + 25 cm BT hold grace = 265 cm < 275 cm TriggerDist -> guaranteed attack chain!
    //   - In Recovery cooldown (Cooldown > 0): Hold calm Idle & face target inside BaseDist - 30 (255 cm, +25 cm grace = 280 cm)
    //     instead of shrinking to 200 cm and issuing pointless close-range walk inputs during the 0.70-0.92s attack interval!
    return AttackCooldownReady()
        ? FMath::Max(95.f, BaseDist - 45.f)
        : FMath::Max(95.f, BaseDist - 30.f);
}

bool ACrystalCorruptedMiner::PrepareAttack(APawn* Victim)
{
    if (!HasAuthority() || !IsValid(Victim) || !GetWorld()) return false;

    const bool bWantBurst = CanCastCrystalBurst(Victim);
    const bool bWantFrenzy = !bWantBurst && CanCastFrenziedCharge(Victim);
    const bool bWantChant = !bWantBurst && !bWantFrenzy && CanCastChant(Victim);
    const bool bWantBasic = !bWantBurst && !bWantFrenzy && !bWantChant && CanBasicPickaxeSwing(Victim);
    if (!bWantBurst && !bWantFrenzy && !bWantChant && !bWantBasic) return false;

    const double Now = GetWorld()->GetTimeSeconds();
    ActiveActionType = bWantBurst ? ECrystalMinerActionType::CrystalBurst
        : (bWantFrenzy ? ECrystalMinerActionType::FrenziedCharge
            : (bWantChant ? ECrystalMinerActionType::CrystalChant : ECrystalMinerActionType::BasicSwing));

    bSkillEffectApplied = false;
    bMinerMeleeConsumed = false;
    bSwingSoundPlayed = false;
    FrenzyHitsTriggeredMask = 0;
    ActiveAttackTime = 0.f;
    FrenzySteerMemory.Reset();
    bRecoveryIdleBlended = false;
    HideBurstWarningRing();
    HideChantTelegraphRing();

    if (ActiveActionType == ECrystalMinerActionType::CrystalBurst)
    {
        NextBurstAt = Now + BurstCooldownSeconds;
        RecoveryTime = 0.85f;
        ActionCue.VariantIndex = 0;
        AttackClip = CrystalBurstClip;
    }
    else if (ActiveActionType == ECrystalMinerActionType::CrystalChant)
    {
        NextChantAt = Now + ChantCooldownSeconds;
        RecoveryTime = 0.82f;
        ActionCue.VariantIndex = 0;
        AttackClip = ChantClip;
    }
    else if (ActiveActionType == ECrystalMinerActionType::FrenziedCharge)
    {
        NextFrenzyAt = Now + FrenzyCooldownSeconds;
        RecoveryTime = 0.92f;
        ActionCue.VariantIndex = 0;
        // Prefer dedicated Colab FrenziedCharge clip once selected/imported; fallback cleanly to heavy pickaxe swing until then.
        AttackClip = FrenziedChargeClip ? FrenziedChargeClip.Get()
            : (!AttackVariants.IsEmpty() ? AttackVariants[FMath::Min(1, AttackVariants.Num() - 1)].Get() : AttackClip.Get());
    }
    else
    {
        RecoveryTime = 0.70f;
        const int32 PoolNum = AttackVariants.Num();
        ActionCue.VariantIndex = PoolNum > 0 ? uint8(FMath::RandRange(0, PoolNum - 1)) : 0;
        if (PoolNum > 0 && AttackVariants[ActionCue.VariantIndex])
        {
            AttackClip = AttackVariants[ActionCue.VariantIndex];
        }
    }

    ActiveClipDuration = AttackClip ? FMath::Max(0.85f, AttackClip->GetPlayLength()) : 1.25f;
    ActionCue.ActionType = ActiveActionType;
    if (++ActionCue.Serial == 0) ActionCue.Serial = 1;
    HandledActionSerial = ActionCue.Serial;
    ForceNetUpdate();
    return true;
}

void ACrystalCorruptedMiner::OnRep_ActionCue()
{
    if (HasAuthority() || ActionCue.Serial == HandledActionSerial) return;
    HandledActionSerial = ActionCue.Serial;
    ActiveActionType = ActionCue.ActionType;
    bSkillEffectApplied = false;
    FrenzyHitsTriggeredMask = 0;

    if (ActiveActionType == ECrystalMinerActionType::CrystalBurst && CrystalBurstClip)
    {
        AttackClip = CrystalBurstClip;
    }
    else if (ActiveActionType == ECrystalMinerActionType::CrystalChant && ChantClip)
    {
        AttackClip = ChantClip;
    }
    else if (ActiveActionType == ECrystalMinerActionType::FrenziedCharge)
    {
        AttackClip = FrenziedChargeClip ? FrenziedChargeClip.Get()
            : (!AttackVariants.IsEmpty() ? AttackVariants[FMath::Min(1, AttackVariants.Num() - 1)].Get() : AttackClip.Get());
    }
    else if (AttackVariants.IsValidIndex(ActionCue.VariantIndex) && AttackVariants[ActionCue.VariantIndex])
    {
        AttackClip = AttackVariants[ActionCue.VariantIndex];
    }
    ActiveClipDuration = AttackClip ? FMath::Max(0.85f, AttackClip->GetPlayLength()) : 1.25f;

    // Multiplayer replication order safety: parent OnRep_State() may fire BEFORE child OnRep_ActionCue()!
    if (State == ENurseState::Attack && AttackClip)
    {
        if (auto* Animation = GetBlendedAnimation())
        {
            FMonsterClipTransition Settings;
            Settings.bContinueOutgoingLoop = true;
            Animation->TransitionTo(AttackClip, false, true, FMath::Max(0.14f, AnimationBlendSeconds), Settings);
            if (ActiveAttackTime > 0.f)
            {
                Animation->SetCombatTime(ActiveAttackTime);
            }
        }
    }
}

void ACrystalCorruptedMiner::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    if (State == ENurseState::Attack)
    {
        bMinerMeleeConsumed = false;
        bSwingSoundPlayed = false;
        bSkillEffectApplied = false;
        bChaseVisualIdle = false;
        VisualLowSpeedChaseSeconds = 0.f;
        FrenzyHitsTriggeredMask = 0;
        ActiveAttackTime = 0.f;
        HideBurstWarningRing();
        HideChantTelegraphRing();

        if (ActiveActionType == ECrystalMinerActionType::CrystalBurst && CrystalBurstClip)
        {
            Clip = CrystalBurstClip;
        }
        else if (ActiveActionType == ECrystalMinerActionType::CrystalChant && ChantClip)
        {
            Clip = ChantClip;
        }
        else if (ActiveActionType == ECrystalMinerActionType::FrenziedCharge)
        {
            Clip = FrenziedChargeClip ? FrenziedChargeClip.Get()
                : (!AttackVariants.IsEmpty() ? AttackVariants[FMath::Min(1, AttackVariants.Num() - 1)].Get() : Clip);
        }
        else if (AttackVariants.IsValidIndex(ActionCue.VariantIndex) && AttackVariants[ActionCue.VariantIndex])
        {
            Clip = AttackVariants[ActionCue.VariantIndex];
        }
        ActiveClipDuration = Clip ? FMath::Max(0.85f, Clip->GetPlayLength()) : 1.25f;
        if (auto* Animation = GetBlendedAnimation())
        {
            FMonsterClipTransition Settings;
            Settings.bContinueOutgoingLoop = true;
            Animation->TransitionTo(Clip, false, true, FMath::Max(0.14f, AnimationBlendSeconds), Settings);
        }
        return;
    }
    HideBurstWarningRing();
    HideChantTelegraphRing();
    Super::StartStateAnimation(Clip, bLoop);
}

void ACrystalCorruptedMiner::StartHitPresentation(UAnimSequence* Clip, float Duration)
{
    HideBurstWarningRing();
    HideChantTelegraphRing();
    bSkillEffectApplied = true;
    Super::StartHitPresentation(Clip, Duration);
}

void ACrystalCorruptedMiner::ReleaseEquipmentOnDeath()
{
    HideBurstWarningRing();
    HideChantTelegraphRing();
    Super::ReleaseEquipmentOnDeath();
}

void ACrystalCorruptedMiner::SetAttackAnimationTime(float Seconds)
{
    ActiveAttackTime = Seconds;
    if (auto* Animation = GetBlendedAnimation())
    {
        Animation->SetCombatTime(Seconds);
    }
    if (State != ENurseState::Attack) return;

    const bool bIsDedicated = (GetNetMode() == NM_DedicatedServer);

    if (ActiveActionType == ECrystalMinerActionType::BasicSwing)
    {
        Super::SetAttackAnimationTime(Seconds);
        return;
    }

    // Special 1: 「吟唱」 — 0.35s soft sapphire telegraph (0.23..0.58s) -> Dual-layer sonic wave + motes + Magic Damage + SAN drain
    if (ActiveActionType == ECrystalMinerActionType::CrystalChant)
    {
        if (!bSkillEffectApplied)
        {
            const float TelegraphStart = FMath::Max(0.f, ChantTriggerTime - 0.35f);
            if (!bIsDedicated && Seconds >= TelegraphStart && Seconds < ChantTriggerTime)
            {
                const float TProg = FMath::Clamp((Seconds - TelegraphStart) / 0.35f, 0.f, 1.f);
                ShowChantTelegraphRing(TProg);
            }
            if (Seconds >= ChantTriggerTime)
            {
                bSkillEffectApplied = true;
                HideChantTelegraphRing();
                if (HasAuthority())
                {
                    ExecuteCrystalChantAuthority();
                }
            }
        }
        return;
    }

    // Special 2: 「魔晶爆发」 — Warning ring (0..0.70s) -> Researcher ResonancePulse burst + Slow + 5-stack Bleed
    if (ActiveActionType == ECrystalMinerActionType::CrystalBurst)
    {
        if (!bSkillEffectApplied)
        {
            if (!bIsDedicated)
            {
                const float Prog = FMath::Clamp(Seconds / FMath::Max(0.1f, BurstTriggerTime), 0.f, 1.f);
                ShowBurstWarningRing(BurstRadiusCM, Prog);
            }
            if (Seconds >= BurstTriggerTime)
            {
                bSkillEffectApplied = true;
                HideBurstWarningRing();
                if (HasAuthority())
                {
                    ExecuteCrystalBurstAuthority();
                }
            }
        }
        return;
    }

    // Special 3: 「狂暴挥击」 — 4 timed multi-hit Physical Pickaxe cleave windows synced 1:1 to polished 60fps v02 tip-speed peaks (0.55s, 1.06s, 1.39s, 1.73s)!
    if (ActiveActionType == ECrystalMinerActionType::FrenziedCharge)
    {
        static constexpr float StrikeFracs[4] = { 0.23f, 0.44f, 0.58f, 0.72f };
        const float Dur = FMath::Max(1.0f, ActiveClipDuration);
        for (int32 Idx = 0; Idx < 4; ++Idx)
        {
            const uint8 Bit = uint8(1u << Idx);
            if ((FrenzyHitsTriggeredMask & Bit) == 0 && Seconds >= Dur * StrikeFracs[Idx])
            {
                FrenzyHitsTriggeredMask |= Bit;
                if (HasAuthority())
                {
                    ExecuteFrenzyCleaveHitAuthority(Idx, Idx == 3);
                }
            }
        }
    }
}

void ACrystalCorruptedMiner::ProcessAttackContact(float Previous, float Current)
{
    if (ActiveActionType == ECrystalMinerActionType::BasicSwing)
    {
        Super::ProcessAttackContact(Previous, Current);
    }
    // Special 1/2/3 dispatch authoritatively inside SetAttackAnimationTime.
}

void ACrystalCorruptedMiner::TraceGroundUnderFeet(FVector& OutGroundPos, FVector& OutGroundNormal) const
{
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 90.f;
    OutGroundPos = GetActorLocation() - FVector(0.f, 0.f, HalfH);
    OutGroundNormal = FVector::UpVector;
    if (const UWorld* World = GetWorld())
    {
        FHitResult Hit;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(CrystalMinerGround), false, this);
        const FVector Start = GetActorLocation() + FVector(0.f, 0.f, 35.f);
        const FVector End = OutGroundPos - FVector(0.f, 0.f, 160.f);
        if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_WorldStatic, Params))
        {
            OutGroundPos = Hit.ImpactPoint;
            if (Hit.ImpactNormal.Z > 0.55f)
            {
                OutGroundNormal = Hit.ImpactNormal;
            }
        }
    }
}

void ACrystalCorruptedMiner::ExecuteCrystalChantAuthority()
{
    if (!HasAuthority() || !GetWorld()) return;

    FVector GroundOrigin, GroundNormal;
    TraceGroundUnderFeet(GroundOrigin, GroundNormal);

    // Hostile-only sonic crystal chant AoE (ZERO friendly fire; cover-occluded)
    TArray<APawn*> AreaOpponents;
    MonsterTargeting::GatherAreaOpponents(GetWorld(), GroundOrigin, ChantRadiusCM + 85.f, AreaOpponents);

    FCollisionQueryParams OccQuery(SCENE_QUERY_STAT(CrystalChantOcclusion), false, this);
    for (APawn* Opp : AreaOpponents)
    {
        if (IsValid(Opp)) OccQuery.AddIgnoredActor(Opp);
    }

    const float MagicDmg = AttackDamage * ChantDamageMultiplier;
    for (APawn* Candidate : AreaOpponents)
    {
        if (!IsValid(Candidate) || Candidate == this || !Candidate->CanBeDamaged()) continue;
        if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

        const APawn* Body = MonsterTargeting::ContactBody(Candidate);
        float BodyRadius = 0.f, BodyHalfH = 0.f;
        if (Body) Body->GetSimpleCollisionCylinder(BodyRadius, BodyHalfH);
        const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
        const FVector FeetLoc = BodyLoc - FVector(0.f, 0.f, BodyHalfH);
        if (FMath::Abs(FeetLoc.Z - GroundOrigin.Z) > 220.f) continue;

        const float Dist2D = FMath::Max(0.f, FVector::Dist2D(BodyLoc, GroundOrigin) - BodyRadius);
        if (Dist2D > ChantRadiusCM) continue;

        const FVector ContactPt = FeetLoc + FVector(0.f, 0.f, 65.f);
        FHitResult BlockHit;
        if (MagicOcclusion::TraceBlocker(GetWorld(), GroundOrigin + GroundNormal * 70.f, ContactPt, OccQuery, BlockHit, this))
        {
            continue;
        }

        // Magic Damage + SAN reduction!
        UGameplayStatics::ApplyDamage(Candidate, MagicDmg, GetController(), this, UStatusMagicDamage::StaticClass());
        if (IsValid(Candidate))
        {
            if (UFPSSurvivalComponent* Survival = Candidate->FindComponentByClass<UFPSSurvivalComponent>())
            {
                Survival->ApplySanityDamage(ChantSanityLoss, 1.f);
            }
        }
    }

    MulticastCrystalChantFX(GroundOrigin, GroundNormal, ChantRadiusCM);
}

void ACrystalCorruptedMiner::ExecuteCrystalBurstAuthority()
{
    if (!HasAuthority() || !GetWorld()) return;

    FVector GroundOrigin, GroundNormal;
    TraceGroundUnderFeet(GroundOrigin, GroundNormal);

    // 1) Shatter solid player IceWalls inside burst radius (matching BlueCrystalResearcher!)
    {
        TArray<FOverlapResult> WallOverlaps;
        FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(CrystalMinerBurstWalls), false, this);
        FCollisionObjectQueryParams WallObj;
        WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
        WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
        TSet<TWeakObjectPtr<AFPSIceWall>> HitWalls;
        if (GetWorld()->OverlapMultiByObjectType(WallOverlaps, GroundOrigin + FVector(0.f, 0.f, 65.f), FQuat::Identity, WallObj, FCollisionShape::MakeSphere(BurstRadiusCM), WallQuery))
        {
            for (const FOverlapResult& Ov : WallOverlaps)
            {
                if (auto* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !HitWalls.Contains(Wall))
                {
                    HitWalls.Add(Wall);
                    const FVector Push = (Wall->GetActorLocation() - GroundOrigin).GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector());
                    FHitResult Hit(Wall, Cast<UPrimitiveComponent>(Wall->GetRootComponent()), Wall->GetActorLocation(), -Push);
                    UGameplayStatics::ApplyPointDamage(Wall, AttackDamage * BurstDamageMultiplier * 1.4f, Push, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
                }
            }
        }
    }

    // 2) Hostile-only AoE Magic Damage + exact Researcher 5s 40% Slow + 5-stack Bleeding + knockback
    TArray<APawn*> AreaOpponents;
    MonsterTargeting::GatherAreaOpponents(GetWorld(), GroundOrigin, BurstRadiusCM + 85.f, AreaOpponents);

    FCollisionQueryParams OccQuery(SCENE_QUERY_STAT(CrystalMinerBurstOcc), false, this);
    for (APawn* Opp : AreaOpponents)
    {
        if (IsValid(Opp)) OccQuery.AddIgnoredActor(Opp);
    }

    const float BurstDmg = AttackDamage * BurstDamageMultiplier;
    for (APawn* Candidate : AreaOpponents)
    {
        if (!IsValid(Candidate) || Candidate == this || !Candidate->CanBeDamaged()) continue;
        if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

        const APawn* Body = MonsterTargeting::ContactBody(Candidate);
        float BodyRadius = 0.f, BodyHalfH = 0.f;
        if (Body) Body->GetSimpleCollisionCylinder(BodyRadius, BodyHalfH);
        const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
        const FVector FeetLoc = BodyLoc - FVector(0.f, 0.f, BodyHalfH);
        if (FMath::Abs(FeetLoc.Z - GroundOrigin.Z) > 190.f) continue;

        const float Dist2D = FMath::Max(0.f, FVector::Dist2D(BodyLoc, GroundOrigin) - BodyRadius);
        if (Dist2D > BurstRadiusCM) continue;

        const FVector ContactPt = FeetLoc + FVector(0.f, 0.f, 55.f);
        FHitResult BlockHit;
        if (MagicOcclusion::TraceBlocker(GetWorld(), GroundOrigin + GroundNormal * 60.f, ContactPt, OccQuery, BlockHit, this))
        {
            continue;
        }

        FVector PushDir = (BodyLoc - GroundOrigin).GetSafeNormal2D();
        if (PushDir.IsNearlyZero()) PushDir = GetActorForwardVector().GetSafeNormal2D();

        const auto* Vitals = Candidate->FindComponentByClass<UFPSCombatHealthComponent>();
        const float HealthBefore = Vitals ? Vitals->Health : 0.f;
        FHitResult Hit(Candidate, Cast<UPrimitiveComponent>(Candidate->GetRootComponent()), ContactPt, -PushDir);
        Hit.TraceStart = GroundOrigin + FVector(0.f, 0.f, 70.f);
        Hit.TraceEnd = ContactPt;

        const float Applied = UGameplayStatics::ApplyPointDamage(
            Candidate, BurstDmg, PushDir, Hit, GetController(), this, UStatusMagicDamage::StaticClass());
        const bool bLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
        if (IsValid(Candidate) && bLanded && !MonsterTargeting::IsDownedArtisan(Candidate))
        {
            if (auto* VictimChar = Cast<ACharacter>(Candidate))
            {
                VictimChar->LaunchCharacter(PushDir * 520.f + FVector(0.f, 0.f, 165.f), false, false);
            }
            if (auto* Status = UCombatStatusFormula::GetOrAdd(Candidate))
            {
                if (BurstSlowSeconds > 0.f)
                {
                    Status->AddSlow(BurstSlowSeconds, 0.40f);
                }
                if (BurstBleedStacks > 0)
                {
                    Status->AddBleedingHit(this, BurstBleedStacks, Hit);
                }
            }
        }
    }

    MulticastCrystalBurstFX(GroundOrigin, BurstRadiusCM);
}

void ACrystalCorruptedMiner::ExecuteFrenzyCleaveHitAuthority(int32 StrikeIndex, bool bFinalStrike)
{
    if (!HasAuthority() || !GetWorld()) return;

    const FVector Origin = GetActorLocation();
    const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
    const float HitDmg = AttackDamage * FrenzyHitDamageMultiplier * (bFinalStrike ? 1.25f : 1.0f);

    TArray<APawn*> Opponents;
    MonsterTargeting::GatherAreaOpponents(GetWorld(), Origin, FrenzyCleaveRadiusCM + 85.f, Opponents);

    for (APawn* Candidate : Opponents)
    {
        if (!IsValid(Candidate) || Candidate == this || !Candidate->CanBeDamaged()) continue;
        if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

        const APawn* Body = MonsterTargeting::ContactBody(Candidate);
        float BodyRadius = 0.f, BodyHalfH = 0.f;
        if (Body) Body->GetSimpleCollisionCylinder(BodyRadius, BodyHalfH);
        const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
        if (FMath::Abs(BodyLoc.Z - Origin.Z) > 150.f) continue;

        const float Dist2D = FMath::Max(0.f, FVector::Dist2D(BodyLoc, Origin) - BodyRadius);
        if (Dist2D > FrenzyCleaveRadiusCM) continue;

        const FVector ToVictim = (BodyLoc - Origin).GetSafeNormal2D();
        if (Dist2D > 65.f && FVector::DotProduct(Fwd, ToVictim) < 0.12f) continue;

        FHitResult Hit(Candidate, Cast<UPrimitiveComponent>(Candidate->GetRootComponent()), BodyLoc, -ToVictim);
        Hit.TraceStart = Origin + FVector(0.f, 0.f, 60.f);
        Hit.TraceEnd = BodyLoc;

        const float Applied = UGameplayStatics::ApplyPointDamage(
            Candidate, HitDmg, ToVictim, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
        if (Applied > 0.f && bFinalStrike && IsValid(Candidate) && !MonsterTargeting::IsDownedArtisan(Candidate))
        {
            if (auto* VictimChar = Cast<ACharacter>(Candidate))
            {
                VictimChar->LaunchCharacter(ToVictim * 460.f + FVector(0.f, 0.f, 130.f), false, false);
            }
        }
    }

    MulticastFrenzySwingFX(uint8(FMath::Clamp(StrikeIndex, 0, 7)));
}

void ACrystalCorruptedMiner::ShowBurstWarningRing(float RadiusCM, float Progress01)
{
    if (GetNetMode() == NM_DedicatedServer || !BurstWarningRing) return;

    if (!bBurstWarningBuilt)
    {
        bBurstWarningBuilt = true;
        UE::Geometry::FDynamicMesh3 RingMesh;
        constexpr int32 Segs = 40;
        const int32 CenterV = RingMesh.AppendVertex(FVector3d(0.0, 0.0, 0.0));
        RingMesh.EnableAttributes();
        UE::Geometry::FDynamicMeshUVOverlay* UVs = RingMesh.Attributes()->PrimaryUV();
        const int32 CenterUV = UVs ? UVs->AppendElement(FVector2f(0.5f, 0.5f)) : -1;
        TArray<int32> RingV, RingUV;
        RingV.Reserve(Segs);
        RingUV.Reserve(Segs);
        for (int32 i = 0; i < Segs; ++i)
        {
            const double A = (2.0 * PI * i) / Segs;
            const double C = FMath::Cos(A), S = FMath::Sin(A);
            RingV.Add(RingMesh.AppendVertex(FVector3d(C * 100.0, S * 100.0, 0.0)));
            if (UVs) RingUV.Add(UVs->AppendElement(FVector2f(float(0.5 + 0.5 * C), float(0.5 + 0.5 * S))));
        }
        for (int32 i = 0; i < Segs; ++i)
        {
            const int32 j = (i + 1) % Segs;
            const int32 Tri = RingMesh.AppendTriangle(CenterV, RingV[i], RingV[j]);
            if (UVs && Tri >= 0) UVs->SetTriangle(Tri, UE::Geometry::FIndex3i(CenterUV, RingUV[i], RingUV[j]));
        }
        BurstWarningRing->SetMesh(MoveTemp(RingMesh));
        if (UMaterialInterface* WarnMat = LoadObject<UMaterialInterface>(nullptr, CrystalMinerPaths::WarningZoneMatPath))
        {
            BurstWarningMID = UMaterialInstanceDynamic::Create(WarnMat, this);
            BurstWarningRing->SetMaterial(0, BurstWarningMID);
        }
    }

    FVector GroundPos, GroundNorm;
    TraceGroundUnderFeet(GroundPos, GroundNorm);
    BurstWarningRing->SetWorldLocationAndRotation(GroundPos + GroundNorm * 4.5f, CrystalMinerPaths::GroundAlignedQuat(GroundNorm));
    const float Scale = FMath::Max(1.f, RadiusCM) / 100.f;
    BurstWarningRing->SetWorldScale3D(FVector(Scale, Scale, 1.f));
    if (BurstWarningMID)
    {
        BurstWarningMID->SetScalarParameterValue(TEXT("Progress"), FMath::Clamp(Progress01, 0.f, 1.f));
        BurstWarningMID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.12f, 0.62f, 1.0f, 1.f));
    }
    BurstWarningRing->SetVisibility(true);
}

void ACrystalCorruptedMiner::HideBurstWarningRing()
{
    if (BurstWarningRing)
    {
        BurstWarningRing->SetVisibility(false);
    }
}

void ACrystalCorruptedMiner::ShowChantTelegraphRing(float Progress01)
{
    if (GetNetMode() == NM_DedicatedServer || !ChantTelegraphRing) return;

    if (!ChantTelegraphRing->GetStaticMesh())
    {
        if (UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, CrystalMinerPaths::PlaneMesh))
        {
            ChantTelegraphRing->SetStaticMesh(Plane);
        }
    }
    if (!ChantTelegraphMID)
    {
        if (UMaterialInterface* WaveMat = LoadObject<UMaterialInterface>(nullptr, CrystalMinerPaths::ChantWaveMatPath))
        {
            ChantTelegraphMID = UMaterialInstanceDynamic::Create(WaveMat, this);
            ChantTelegraphRing->SetMaterial(0, ChantTelegraphMID);
            ChantTelegraphMID->SetScalarParameterValue(TEXT("TelegraphMode"), 1.f);
            ChantTelegraphMID->SetScalarParameterValue(TEXT("OpacityScale"), 0.24f);
            ChantTelegraphMID->SetScalarParameterValue(TEXT("BreakupStrength"), 0.f);
        }
    }

    FVector GroundPos, GroundNorm;
    TraceGroundUnderFeet(GroundPos, GroundNorm);
    const float P = FMath::Clamp(Progress01, 0.f, 1.f);
    // Softly contracts inward from 225 cm -> 145 cm around boots as Boss arches back to unleash the sonic wave!
    const float CurR = FMath::Lerp(225.f, 145.f, FMath::SmoothStep(0.f, 1.f, P));
    const float S = CurR / 50.f;
    ChantTelegraphRing->SetWorldLocationAndRotation(GroundPos + GroundNorm * 5.0f, CrystalMinerPaths::GroundAlignedQuat(GroundNorm));
    ChantTelegraphRing->SetWorldScale3D(FVector(S, S, 1.f));
    if (ChantTelegraphMID)
    {
        ChantTelegraphMID->SetScalarParameterValue(TEXT("Progress"), P);
        ChantTelegraphMID->SetScalarParameterValue(TEXT("WaveTime"), P * 0.35f);
        ChantTelegraphMID->SetScalarParameterValue(TEXT("OpacityScale"), 0.24f);
        ChantTelegraphMID->SetScalarParameterValue(TEXT("TelegraphMode"), 1.f);
    }
    ChantTelegraphRing->SetVisibility(true);
}

void ACrystalCorruptedMiner::HideChantTelegraphRing()
{
    if (ChantTelegraphRing && ChantTelegraphRing->IsVisible())
    {
        ChantTelegraphRing->SetVisibility(false);
    }
}

void ACrystalCorruptedMiner::MulticastCrystalChantFX_Implementation(FVector_NetQuantize GroundOrigin, FVector_NetQuantizeNormal GroundNormal, float RadiusCM)
{
    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;

    const FVector Origin(GroundOrigin);
    const FVector Normal = FVector(GroundNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);

    if (ChantSound)
    {
        UGameplayStatics::PlaySoundAtLocation(
            this, ChantSound, Origin + FVector(0.f, 0.f, 165.f),
            1.12f, FMath::FRandRange(1.06f, 1.16f), 0.f, GetCachedSoundAttenuation(2800.f));
    }
    if (CrystalBurstSound)
    {
        UGameplayStatics::PlaySoundAtLocation(
            this, CrystalBurstSound, Origin + FVector(0.f, 0.f, 130.f),
            0.55f, FMath::FRandRange(1.22f, 1.32f), 0.f, GetCachedSoundAttenuation(2400.f));
    }

    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* Wave = GetWorld()->SpawnActor<ACrystalChantWaveVFX>(Origin, FRotator::ZeroRotator, SP))
    {
        Wave->InitializeWave(Origin, Normal, RadiusCM, 1.15f);
    }
}

void ACrystalCorruptedMiner::MulticastCrystalBurstFX_Implementation(FVector_NetQuantize GroundOrigin, float RadiusCM)
{
    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;

    const FVector Loc(GroundOrigin);
    if (CrystalBurstSound)
    {
        UGameplayStatics::PlaySoundAtLocation(
            this, CrystalBurstSound, Loc + FVector(0.f, 0.f, 120.f),
            1.25f, FMath::FRandRange(0.94f, 1.02f), 0.f, GetCachedSoundAttenuation(2600.f));
    }

    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* VFX = GetWorld()->SpawnActor<ABlueCrystalPulseBurstVFX>(Loc, FRotator::ZeroRotator, SP))
    {
        VFX->LaunchPulseBurst(Loc, RadiusCM, 1.22f);
    }
}

void ACrystalCorruptedMiner::MulticastFrenzySwingFX_Implementation(uint8 StrikeIndex)
{
    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    if (SwingAttackSound)
    {
        const float Pitch = 0.94f + 0.05f * float(StrikeIndex % 4);
        UGameplayStatics::PlaySoundAtLocation(
            this, SwingAttackSound, GetActorLocation() + FVector(0.f, 0.f, 120.f),
            1.05f, Pitch, 0.f, GetCachedSoundAttenuation(2200.f));
    }
}

ACrystalChantWaveVFX* ACrystalCorruptedMiner::SpawnChantWavePreviewForQA(float Progress01, float RadiusCM, FVector CameraWorldLocation)
{
    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return nullptr;
    FVector GroundPos, GroundNorm;
    TraceGroundUnderFeet(GroundPos, GroundNorm);
    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* Wave = GetWorld()->SpawnActor<ACrystalChantWaveVFX>(GroundPos + GroundNorm * 5.5f, CrystalMinerPaths::GroundAlignedQuat(GroundNorm).Rotator(), SP))
    {
        Wave->SetPreviewProgress(Progress01, RadiusCM, CameraWorldLocation);
        return Wave;
    }
    return nullptr;
}
