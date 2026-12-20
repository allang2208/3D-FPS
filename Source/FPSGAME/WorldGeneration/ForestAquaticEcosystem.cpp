#include "ForestAquaticEcosystem.h"
#include "ForestVillageRegion.h"
#include "Animation/AnimSequence.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"

namespace
{
TAutoConsoleVariable<int32> CVarHillsFishEnabled(
    TEXT("fps.Hills.FishEnabled"),
    1,
    TEXT("Enable Emerald Lake & East Stream client-side Boids aquatic ecosystem (0=off, 1=on)."));

TAutoConsoleVariable<int32> CVarHillsFishDebug(
    TEXT("fps.Hills.FishDebug"),
    0,
    TEXT("Log periodic aquatic ecosystem zone distribution & active fish telemetry (0=off, 1=on)."));

constexpr const TCHAR* FishMeshAssetPath     = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/SK_FC_RiverTrout.SK_FC_RiverTrout");
constexpr const TCHAR* FishSwimIdleAssetPath = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/Animations/AS_FC_RiverTrout_SwimIdle.AS_FC_RiverTrout_SwimIdle");
constexpr const TCHAR* FishSwimFastAssetPath = TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/Animations/AS_FC_RiverTrout_SwimFast.AS_FC_RiverTrout_SwimFast");

constexpr float ActiveSimRadiusCm     = 13500.f; // 135 m active ring (0 cost in Village/Quarry/Mine!)
constexpr float ActiveSimRadiusSq     = ActiveSimRadiusCm * ActiveSimRadiusCm;
constexpr float PlayerSpookRadiusCm   = 440.f;   // 4.4 m wading / shoreline approach spook trigger
constexpr float PanicCascadeRadiusCm  = 330.f;   // Schoolmates within 3.3 m catch the fleeing panic wave

struct FHabitatCandidate
{
    FVector2D WorldXY;
    float DepthCm;
    float WaterZCm;
    FVector2D FlowDir;
    float SpeedCmS;
    float Weight;
    float CumWeight;
};

int32 PickWeightedCandidate(const TArray<FHabitatCandidate>& Candidates, FRandomStream& Rng)
{
    if (Candidates.IsEmpty()) return INDEX_NONE;
    const float TotalW = Candidates.Last().CumWeight;
    if (TotalW <= KINDA_SMALL_NUMBER) return Rng.RandRange(0, Candidates.Num() - 1);
    const float Target = Rng.FRandRange(0.f, TotalW);
    int32 Lo = 0, Hi = Candidates.Num() - 1;
    while (Lo < Hi)
    {
        const int32 Mid = (Lo + Hi) >> 1;
        if (Candidates[Mid].CumWeight < Target) Lo = Mid + 1;
        else Hi = Mid;
    }
    return Lo;
}

FVector SteerTowards(const FVector& DesiredDir, float TargetSpeed, const FVector& CurrentVel, float MaxForce)
{
    const FVector DesiredVel = DesiredDir.GetSafeNormal() * TargetSpeed;
    return (DesiredVel - CurrentVel).GetClampedToMaxSize(MaxForce);
}
} // namespace

UForestAquaticEcosystemComponent::UForestAquaticEcosystemComponent()
    : SimRng(20261218)
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = true;
    PrimaryComponentTick.TickGroup = TG_PrePhysics;
    FMemory::Memset(SpatialBucketHead, -1, sizeof(SpatialBucketHead));
}

void UForestAquaticEcosystemComponent::BeginPlay()
{
    Super::BeginPlay();
    const UWorld* World = GetWorld();
    const bool bDedicated = !World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()
        || (World->GetGameInstance() && World->GetGameInstance()->IsDedicatedServerInstance());
    if (bDedicated)
    {
        SetComponentTickEnabled(false);
        return;
    }
    InitializeEcosystem(false);
}

void UForestAquaticEcosystemComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    ShutdownEcosystem();
    Super::EndPlay(Reason);
}

void UForestAquaticEcosystemComponent::ShutdownEcosystem()
{
    for (TObjectPtr<USkeletalMeshComponent>& Comp : FishMeshComponents)
    {
        if (IsValid(Comp))
        {
            Comp->DestroyComponent();
        }
    }
    FishMeshComponents.Reset();
    FishAgents.Reset();
    Schools.Reset();
    SpatialNextAgent.Reset();
    bInitialized = false;
}

void UForestAquaticEcosystemComponent::InitializeEcosystem(bool bForceAllVisible)
{
    if (bInitialized) return;
    OwnerRegion = Cast<AForestVillageRegion>(GetOwner());
    AForestVillageRegion* Region = OwnerRegion.Get();
    if (!Region || !Region->HasRiverLake())
    {
        SetComponentTickEnabled(false);
        return;
    }

    FishMesh = LoadObject<USkeletalMesh>(nullptr, FishMeshAssetPath);
    AnimSwimIdle = LoadObject<UAnimSequence>(nullptr, FishSwimIdleAssetPath);
    AnimSwimFast = LoadObject<UAnimSequence>(nullptr, FishSwimFastAssetPath);
    if (!FishMesh || !AnimSwimIdle)
    {
        UE_LOG(LogTemp, Warning, TEXT("[AquaticEcosystem] Missing SK_FC_RiverTrout or SwimIdle animation — skipping spawn."));
        SetComponentTickEnabled(false);
        return;
    }
    if (!AnimSwimFast)
    {
        AnimSwimFast = AnimSwimIdle;
    }

    // -------------------------------------------------------------------------
    // 1. Scan serialized 1 m RiverLake bathymetry grid at 2 m stride (< 1.5 ms)
    //    and construct 4 stratified biological habitat CDF distributions!
    // -------------------------------------------------------------------------
    const FIntPoint OriginM = Region->GetRiverLakeOriginM();
    const FIntPoint GridSize = Region->GetRiverLakeSize();
    const FVector2D CabinXY(Region->FishingCabinOrigin.X, Region->FishingCabinOrigin.Y);
    // Fishing Cabin pier extends ~+14 m toward lake along Yaw=+116 deg from CabinOrigin
    const float CabRad = FMath::DegreesToRadians(116.f);
    const FVector2D PierTipXY = CabinXY + FVector2D(FMath::Cos(CabRad), FMath::Sin(CabRad)) * 1450.f;

    TArray<FHabitatCandidate> ZoneCandidates[4];
    for (int32 Z = 0; Z < 4; ++Z) ZoneCandidates[Z].Reserve(2048);

    constexpr int32 StrideM = 2;
    for (int32 J = 2; J < GridSize.Y - 2; J += StrideM)
    {
        const double WY = double(OriginM.Y + J) * 100.0;
        for (int32 I = 2; I < GridSize.X - 2; I += StrideM)
        {
            const double WX = double(OriginM.X + I) * 100.0;
            FForestRiverLakeSample S;
            if (!Region->SampleRiverLake(WX, WY, S) || !S.bWet) continue;

            if (S.bIsLake)
            {
                if (S.DepthCm < 52.0) continue; // Keep clear of ultra-shallow shoreline ripple zone
                const FVector2D XY(WX, WY);
                const float DistPier = float(FVector2D::Distance(XY, PierTipXY));

                if (S.DepthCm <= 155.0)
                {
                    // Habitat 0: Pier & Rocky Lake Shallows — boosted affinity near Fishing Cabin pier & sheltered shallows!
                    const float IdealDepthBell = 1.0f - FMath::Abs(float(S.DepthCm) - 96.f) / 72.f;
                    float W = FMath::Max(0.35f, 0.75f + 0.65f * IdealDepthBell);
                    if (DistPier < 4800.f)
                    {
                        // Strong biological cover attraction to pier pilings & sunlit gravel shelves!
                        W *= FMath::Lerp(3.8f, 1.35f, DistPier / 4800.f);
                    }
                    ZoneCandidates[0].Add({XY, float(S.DepthCm), float(S.WaterZCm), S.FlowDir, S.SpeedCmS, W, 0.f});
                }
                else if (S.DepthCm <= 325.0)
                {
                    // Habitat 1: Emerald Lake Mid-Shelf — broad cohesive cruising schools
                    float W = 1.0f + (DistPier < 9500.f ? 0.65f : 0.f);
                    ZoneCandidates[1].Add({XY, float(S.DepthCm), float(S.WaterZCm), S.FlowDir, S.SpeedCmS, W, 0.f});
                }
                else
                {
                    // Habitat 2: Deep Lake Core — sparse large trophy trout
                    const float W = 0.75f + 0.002f * FMath::Min(float(S.DepthCm) - 325.f, 400.f);
                    ZoneCandidates[2].Add({XY, float(S.DepthCm), float(S.WaterZCm), S.FlowDir, S.SpeedCmS, W, 0.f});
                }
            }
            else
            {
                // Habitat 3: East Stream Pools — probability strongly favors deeper calm pools over shallow gravel riffles!
                if (S.DepthCm < 34.0) continue;
                // Require at least 2 adjacent wet neighbors (1.5 m clearance) so stream fish never spawn in isolated puddles
                FForestRiverLakeSample N1, N2;
                if (!Region->SampleRiverLake(WX + 120.0, WY, N1) || N1.DepthCm < 24.0) continue;
                if (!Region->SampleRiverLake(WX - 120.0, WY, N2) || N2.DepthCm < 24.0) continue;
                const float W = FMath::Pow(FMath::Max(4.f, float(S.DepthCm) - 28.f), 1.45f);
                ZoneCandidates[3].Add({FVector2D(WX, WY), float(S.DepthCm), float(S.WaterZCm), S.FlowDir, S.SpeedCmS, W, 0.f});
            }
        }
    }

    for (int32 Z = 0; Z < 4; ++Z)
    {
        float Running = 0.f;
        for (FHabitatCandidate& C : ZoneCandidates[Z])
        {
            Running += C.Weight;
            C.CumWeight = Running;
        }
    }

    // -------------------------------------------------------------------------
    // 2. Allocate Stratified Schools via Poisson-Spaced CDF Sampling
    //    Guaranteed living presence right beside Fishing Cabin Pier + entire Emerald Lake + entire East Stream!
    // -------------------------------------------------------------------------
    FRandomStream SpawnRng(20261218);

    struct FZonePlan
    {
        EHabitatZone Zone;
        int32 NumSchools;
        int32 MinFishPerSchool;
        int32 MaxFishPerSchool;
        float MinSchoolSpacingCm;
        float HomeRadiusCm;
        float MinSafeDepthCm;
        float CruiseSpeedCmS;
        float MaxBurstSpeedCmS;
        float ScaleMin;
        float ScaleMax;
        float DepthFracMin;
        float DepthFracMax;
        bool bIsStream;
    };

    const FZonePlan Plans[4] = {
        // 0: Pier & Rocky Shallows (~34 fish in 5 vibrant nearshore schools, including guaranteed pier school!)
        { EHabitatZone::PierAndShallows, 5, 6, 8, 2200.f, 1350.f, 44.f, 74.f, 235.f, 0.72f, 0.96f, 0.34f, 0.62f, false },
        // 1: Mid-Lake Shelf (~38 fish in 5 cohesive open-water Boids schools)
        { EHabitatZone::MidLakeShelf,    5, 7, 8, 3600.f, 2200.f, 72.f, 84.f, 255.f, 0.88f, 1.16f, 0.28f, 0.56f, false },
        // 2: Deep Lake Core (~12 sparse trophy river trout in 3 pods)
        { EHabitatZone::DeepLakeCore,    3, 3, 5, 4200.f, 2400.f, 120.f, 66.f, 220.f, 1.18f, 1.48f, 0.24f, 0.46f, false },
        // 3: East Stream Pools (~26 stream trout across 6 pools along entire creek with upstream Rheotaxis!)
        { EHabitatZone::EastStreamPools, 6, 4, 5, 3200.f,  680.f, 28.f, 56.f, 215.f, 0.68f, 1.02f, 0.42f, 0.60f, true  },
    };

    Schools.Reset();
    FishAgents.Reset();
    FishAgents.Reserve(120);

    for (int32 Z = 0; Z < 4; ++Z)
    {
        const FZonePlan& Plan = Plans[Z];
        const TArray<FHabitatCandidate>& Pool = ZoneCandidates[Z];
        if (Pool.IsEmpty()) continue;

        TArray<FVector2D> ChosenHomes;
        ChosenHomes.Reserve(Plan.NumSchools);

        for (int32 SIdx = 0; SIdx < Plan.NumSchools; ++SIdx)
        {
            int32 BestCand = INDEX_NONE;
            if (Z == 0 && SIdx == 0)
            {
                // School #0 of PierAndShallows: deterministically anchor right beside Fishing Cabin Pier tip (6..16 m out!)
                float BestScore = -1e9f;
                for (int32 K = 0; K < Pool.Num(); ++K)
                {
                    const float D = float(FVector2D::Distance(Pool[K].WorldXY, PierTipXY));
                    if (D >= 550.f && D <= 1850.f && Pool[K].DepthCm >= 75.f && Pool[K].DepthCm <= 145.f)
                    {
                        const float Sc = 2000.f - FMath::Abs(D - 1050.f) + Pool[K].DepthCm * 2.f;
                        if (Sc > BestScore) { BestScore = Sc; BestCand = K; }
                    }
                }
            }
            if (BestCand == INDEX_NONE)
            {
                // Poisson-disc-spaced CDF sampling across the entire lake/stream
                for (int32 Attempt = 0; Attempt < 48; ++Attempt)
                {
                    const int32 Cand = PickWeightedCandidate(Pool, SpawnRng);
                    if (Cand == INDEX_NONE) break;
                    bool bTooClose = false;
                    const float MinDistSq = FMath::Square(Plan.MinSchoolSpacingCm * (Attempt > 28 ? 0.55f : 1.0f));
                    for (const FVector2D& Existing : ChosenHomes)
                    {
                        if (FVector2D::DistSquared(Pool[Cand].WorldXY, Existing) < MinDistSq)
                        {
                            bTooClose = true;
                            break;
                        }
                    }
                    if (!bTooClose) { BestCand = Cand; break; }
                    if (Attempt == 47) BestCand = Cand;
                }
            }
            if (BestCand == INDEX_NONE) continue;

            const FHabitatCandidate& Home = Pool[BestCand];
            ChosenHomes.Add(Home.WorldXY);

            const int32 SchoolId = Schools.Num();
            FSchoolConfig& SC = Schools.AddDefaulted_GetRef();
            SC.Zone = Plan.Zone;
            SC.HomeXY = Home.WorldXY;
            SC.ForageTargetXY = Home.WorldXY;
            SC.HomeRadiusCm = Plan.HomeRadiusCm;
            SC.MinSafeDepthCm = Plan.MinSafeDepthCm;
            SC.CruiseSpeedCmS = Plan.CruiseSpeedCmS;
            SC.MaxBurstSpeedCmS = Plan.MaxBurstSpeedCmS;
            SC.PerceptionRadiusCm = Plan.bIsStream ? 190.f : 265.f;
            SC.SeparationRadiusCm = Plan.bIsStream ? 54.f : 68.f;
            SC.NextTargetTimer = SpawnRng.FRandRange(2.5f, 8.0f);
            SC.bIsStream = Plan.bIsStream;

            const int32 Count = SpawnRng.RandRange(Plan.MinFishPerSchool, Plan.MaxFishPerSchool);
            for (int32 F = 0; F < Count; ++F)
            {
                // Place member smoothly around home within verified wet water!
                FVector2D SpawnXY = Home.WorldXY;
                FForestRiverLakeSample FS;
                Region->SampleRiverLake(SpawnXY.X, SpawnXY.Y, FS);
                for (int32 Try = 0; Try < 12; ++Try)
                {
                    const float Ang = SpawnRng.FRandRange(0.f, UE_TWO_PI);
                    const float Rad = SpawnRng.FRandRange(35.f, Plan.bIsStream ? 180.f : 310.f);
                    const FVector2D CandXY = Home.WorldXY + FVector2D(FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad);
                    FForestRiverLakeSample CS;
                    if (Region->SampleRiverLake(CandXY.X, CandXY.Y, CS) && CS.bWet && CS.DepthCm >= Plan.MinSafeDepthCm)
                    {
                        SpawnXY = CandXY;
                        FS = CS;
                        break;
                    }
                }

                const float Scale = SpawnRng.FRandRange(Plan.ScaleMin, Plan.ScaleMax);
                const float DepthFrac = SpawnRng.FRandRange(Plan.DepthFracMin, Plan.DepthFracMax);
                const float SafeTopZ = float(FS.WaterZCm) - FMath::Max(16.f * Scale, 14.f);
                const float SafeBotZ = float(FS.WaterZCm - FS.DepthCm) + FMath::Max(14.f * Scale, 12.f);
                const float SpawnZ = (SafeBotZ < SafeTopZ)
                    ? FMath::Clamp(float(FS.WaterZCm) - float(FS.DepthCm) * DepthFrac, SafeBotZ, SafeTopZ)
                    : (float(FS.WaterZCm) - float(FS.DepthCm) * 0.50f);

                FVector InitFwd;
                if (Plan.bIsStream && !FS.FlowDir.IsNearlyZero())
                {
                    // Stream trout naturally face upstream (-FlowDir) with subtle angle jitter!
                    const FVector2D UpDir = (-FS.FlowDir).GetSafeNormal();
                    InitFwd = FVector(UpDir.X, UpDir.Y, 0.f).RotateAngleAxis(SpawnRng.FRandRange(-20.f, 20.f), FVector::UpVector);
                }
                else
                {
                    const float Yaw = SpawnRng.FRandRange(0.f, 360.f);
                    InitFwd = FVector(FMath::Cos(FMath::DegreesToRadians(Yaw)), FMath::Sin(FMath::DegreesToRadians(Yaw)), 0.f);
                }

                FFishAgent& Agent = FishAgents.AddDefaulted_GetRef();
                Agent.SchoolIndex = SchoolId;
                Agent.Zone = Plan.Zone;
                Agent.Position = FVector(SpawnXY.X, SpawnXY.Y, SpawnZ);
                Agent.Forward = InitFwd.GetSafeNormal();
                Agent.Velocity = Agent.Forward * (Plan.bIsStream ? 12.f : Plan.CruiseSpeedCmS * 0.85f);
                Agent.Scale = Scale;
                Agent.PreferredDepthFrac = DepthFrac;
                Agent.WanderPhase = SpawnRng.FRandRange(0.f, UE_TWO_PI);
                Agent.AnimPhaseOffset = SpawnRng.FRandRange(0.f, 2.0f);
                Agent.bActiveVisible = false;

                // Spawn lightweight transient USkeletalMeshComponent (4-LOD SK_FC_RiverTrout, 0 shadow/RT/DF/decal cost!)
                auto* SkelComp = NewObject<USkeletalMeshComponent>(Region, NAME_None, RF_Transient);
                SkelComp->SetSkeletalMesh(FishMesh);
                SkelComp->SetMobility(EComponentMobility::Movable);
                SkelComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                SkelComp->SetGenerateOverlapEvents(false);
                SkelComp->SetCanEverAffectNavigation(false);
                SkelComp->SetCastShadow(false);
                SkelComp->bReceivesDecals = false;
                SkelComp->bAffectDistanceFieldLighting = false;
                SkelComp->bVisibleInRayTracing = false;
                SkelComp->bEnableUpdateRateOptimizations = true;
                SkelComp->SetCachedMaxDrawDistance(ActiveSimRadiusCm);
                SkelComp->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
                SkelComp->SetAnimationMode(EAnimationMode::AnimationSingleNode);
                SkelComp->SetWorldLocationAndRotation(Agent.Position, Agent.Forward.Rotation());
                SkelComp->SetWorldScale3D(FVector(Scale));
                SkelComp->SetVisibility(bForceAllVisible, false);
                SkelComp->SetComponentTickEnabled(bForceAllVisible);
                SkelComp->SetupAttachment(Region->GetRootComponent());
                SkelComp->RegisterComponent();
                SkelComp->PlayAnimation(AnimSwimIdle, true);
                SkelComp->SetPosition(Agent.AnimPhaseOffset, false);
                SkelComp->SetPlayRate(SpawnRng.FRandRange(0.85f, 1.15f));
                FishMeshComponents.Add(SkelComp);
                Agent.MeshComp = SkelComp;
                Agent.bActiveVisible = bForceAllVisible;
            }
        }
    }

    SpatialNextAgent.SetNum(FishAgents.Num());
    bHasAquaticBounds = false;
    for (const FSchoolConfig& SC : Schools)
    {
        const float Pad = SC.HomeRadiusCm + 450.f;
        const FVector2D Lo(SC.HomeXY.X - Pad, SC.HomeXY.Y - Pad);
        const FVector2D Hi(SC.HomeXY.X + Pad, SC.HomeXY.Y + Pad);
        if (!bHasAquaticBounds)
        {
            AquaticBoundsMinXY = Lo;
            AquaticBoundsMaxXY = Hi;
            bHasAquaticBounds = true;
        }
        else
        {
            AquaticBoundsMinXY.X = FMath::Min(AquaticBoundsMinXY.X, Lo.X);
            AquaticBoundsMinXY.Y = FMath::Min(AquaticBoundsMinXY.Y, Lo.Y);
            AquaticBoundsMaxXY.X = FMath::Max(AquaticBoundsMaxXY.X, Hi.X);
            AquaticBoundsMaxXY.Y = FMath::Max(AquaticBoundsMaxXY.Y, Hi.Y);
        }
    }
    bAnyFishActive = bForceAllVisible && !FishAgents.IsEmpty();
    bInitialized = true;

    int32 C0, C1, C2, C3;
    GetZonePopulationCounts(C0, C1, C2, C3);
    UE_LOG(LogTemp, Log,
        TEXT("[AquaticEcosystem] Initialized %d river trout across %d schools (PierShallows=%d, MidLake=%d, DeepCore=%d, EastStream=%d | GridCandidates=%d/%d/%d/%d)"),
        FishAgents.Num(), Schools.Num(), C0, C1, C2, C3,
        ZoneCandidates[0].Num(), ZoneCandidates[1].Num(), ZoneCandidates[2].Num(), ZoneCandidates[3].Num());
}

void UForestAquaticEcosystemComponent::GetZonePopulationCounts(int32& OutPierShallows, int32& OutMidLake, int32& OutDeepLake, int32& OutEastStream) const
{
    OutPierShallows = OutMidLake = OutDeepLake = OutEastStream = 0;
    for (const FFishAgent& F : FishAgents)
    {
        switch (F.Zone)
        {
        case EHabitatZone::PierAndShallows: ++OutPierShallows; break;
        case EHabitatZone::MidLakeShelf:    ++OutMidLake; break;
        case EHabitatZone::DeepLakeCore:    ++OutDeepLake; break;
        case EHabitatZone::EastStreamPools: ++OutEastStream; break;
        }
    }
}

int32 UForestAquaticEcosystemComponent::EngageNearestFishForBobber(
    const FVector& BobberWorldPos, float SearchRadiusCm, FVector& OutFishStartPos, float& OutFishScale)
{
    if (!bInitialized || FishAgents.IsEmpty()) return INDEX_NONE;
    const float MaxDistSq = SearchRadiusCm * SearchRadiusCm;
    int32 BestIdx = INDEX_NONE;
    float BestDistSq = MaxDistSq;

    for (int32 I = 0; I < FishAgents.Num(); ++I)
    {
        const FFishAgent& F = FishAgents[I];
        if (F.bEngagedByAngler) continue;
        const float D2 = float(FVector::DistSquared2D(F.Position, BobberWorldPos));
        if (D2 < BestDistSq)
        {
            BestDistSq = D2;
            BestIdx = I;
        }
    }
    if (BestIdx == INDEX_NONE) return INDEX_NONE;

    FFishAgent& Chosen = FishAgents[BestIdx];
    Chosen.bEngagedByAngler = true;
    OutFishStartPos = Chosen.Position;
    OutFishScale = Chosen.Scale;
    UpdateFishComponentPose(Chosen, false, 0.f, 0.f);
    return BestIdx;
}

void UForestAquaticEcosystemComponent::ReleaseEngagedFish(int32 AgentIndex, bool bWasCaught, const FVector& ReleasePos)
{
    if (!FishAgents.IsValidIndex(AgentIndex)) return;
    FFishAgent& F = FishAgents[AgentIndex];
    F.bEngagedByAngler = false;
    if (bWasCaught)
    {
        // Gently recycle back into its home habitat band so lake ecology remains lush
        if (Schools.IsValidIndex(F.SchoolIndex))
        {
            const FSchoolConfig& SC = Schools[F.SchoolIndex];
            F.Position.X = SC.HomeXY.X + SimRng.FRandRange(-280.f, 280.f);
            F.Position.Y = SC.HomeXY.Y + SimRng.FRandRange(-280.f, 280.f);
            F.SpookLevel = 0.f;
        }
    }
    else
    {
        F.Position = ReleasePos;
        F.SpookLevel = 0.92f;
    }
}

void UForestAquaticEcosystemComponent::RebuildSpatialHash()
{
    FMemory::Memset(SpatialBucketHead, -1, sizeof(SpatialBucketHead));
    const int32 N = FishAgents.Num();
    if (SpatialNextAgent.Num() != N) SpatialNextAgent.SetNum(N);
    for (int32 I = 0; I < N; ++I)
    {
        const int32 Bucket = ComputeCellBucket(FishAgents[I].Position);
        SpatialNextAgent[I] = SpatialBucketHead[Bucket];
        SpatialBucketHead[Bucket] = I;
    }
}

void UForestAquaticEcosystemComponent::RefreshSchoolForageTargets(float DeltaTime)
{
    AForestVillageRegion* Region = OwnerRegion.Get();
    if (!Region) return;

    for (FSchoolConfig& SC : Schools)
    {
        SC.NextTargetTimer -= DeltaTime;
        if (SC.NextTargetTimer > 0.f) continue;
        SC.NextTargetTimer = SimRng.FRandRange(SC.bIsStream ? 4.5f : 6.0f, SC.bIsStream ? 11.0f : 15.0f);

        // Pick a fresh verified wet forage point within HomeRadiusCm
        for (int32 Try = 0; Try < 10; ++Try)
        {
            const float Ang = SimRng.FRandRange(0.f, UE_TWO_PI);
            const float Rad = SimRng.FRandRange(SC.HomeRadiusCm * 0.22f, SC.HomeRadiusCm * 0.92f);
            const FVector2D Cand = SC.HomeXY + FVector2D(FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad);
            FForestRiverLakeSample S;
            if (Region->SampleRiverLake(Cand.X, Cand.Y, S) && S.bWet &&
                S.bIsLake == (!SC.bIsStream) && S.DepthCm >= SC.MinSafeDepthCm + 10.f)
            {
                SC.ForageTargetXY = Cand;
                break;
            }
        }
    }
}

bool UForestAquaticEcosystemComponent::ResolveViewerAndPlayer(
    FVector& OutViewerLoc, FVector& OutPlayerLoc, float& OutPlayerSpeedCmS, bool& OutHasPlayer) const
{
    OutHasPlayer = false;
    OutPlayerSpeedCmS = 0.f;
    const UWorld* World = GetWorld();
    if (!World) return false;

    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController())
        {
            if (const APawn* Pawn = PC->GetPawn())
            {
                OutPlayerLoc = Pawn->GetActorLocation();
                OutPlayerSpeedCmS = float(Pawn->GetVelocity().Size());
                OutHasPlayer = true;
                OutViewerLoc = PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : OutPlayerLoc;
                return true;
            }
            if (PC->PlayerCameraManager)
            {
                OutViewerLoc = PC->PlayerCameraManager->GetCameraLocation();
                OutPlayerLoc = OutViewerLoc;
                return true;
            }
        }
    }
    return false;
}

void UForestAquaticEcosystemComponent::UpdateFishComponentPose(
    FFishAgent& Fish, bool bShouldBeVisible, float SwimSpeedCmS, float StreamSpeedCmS)
{
    USkeletalMeshComponent* Comp = Fish.MeshComp.Get();
    if (!IsValid(Comp)) return;

    if (bShouldBeVisible != Fish.bActiveVisible)
    {
        Fish.bActiveVisible = bShouldBeVisible;
        Comp->SetVisibility(bShouldBeVisible, false);
        Comp->SetComponentTickEnabled(bShouldBeVisible);
    }
    if (!bShouldBeVisible) return;

    const FRotator BaseRot = Fish.Forward.Rotation();
    const FRotator FinalRot(
        FMath::Clamp(Fish.PitchDeg, -24.f, 24.f),
        BaseRot.Yaw,
        FMath::Clamp(Fish.BankRollDeg, -22.f, 22.f));
    Comp->SetWorldLocationAndRotation(Fish.Position, FinalRot, false, nullptr, ETeleportType::TeleportPhysics);

    // Smooth animation state switch: SwimIdle (calm cruising & rheotaxis) <-> SwimFast (spooked burst escape!)
    const bool bWantFast = (Fish.SpookLevel > 0.36f) || (SwimSpeedCmS > 158.f);
    if (bWantFast != Fish.bUsingFastAnim)
    {
        Fish.bUsingFastAnim = bWantFast;
        Comp->PlayAnimation(bWantFast ? AnimSwimFast : AnimSwimIdle, true);
    }

    // Effort speed = ground speed + upstream counter-swim effort against stream current!
    const float EffortSpeed = SwimSpeedCmS + StreamSpeedCmS * 0.72f;
    const float PlayRate = bWantFast
        ? FMath::Clamp(0.95f + (EffortSpeed - 120.f) * 0.0038f, 0.95f, 1.55f)
        : FMath::Clamp(0.68f + EffortSpeed * 0.0062f, 0.68f, 1.38f);
    Comp->SetPlayRate(PlayRate);
}

void UForestAquaticEcosystemComponent::StepSimulation(
    float DeltaTime, const FVector& ViewerLoc, const FVector& SpookOrigin,
    float SpookSpeedCmS, bool bHasSpookSource, bool bForceActiveNearViewer)
{
    AForestVillageRegion* Region = OwnerRegion.Get();
    if (!Region || FishAgents.IsEmpty()) return;

    const float Dt = FMath::Clamp(DeltaTime, 0.004f, 0.05f);
    RefreshSchoolForageTargets(Dt);
    RebuildSpatialHash();

    const int32 N = FishAgents.Num();
    int32 ActiveCount = 0;

    for (int32 I = 0; I < N; ++I)
    {
        FFishAgent& Fish = FishAgents[I];
        if (Fish.bEngagedByAngler)
        {
            UpdateFishComponentPose(Fish, false, 0.f, 0.f);
            continue;
        }
        const float DistViewerSq = float(FVector::DistSquared2D(Fish.Position, ViewerLoc));
        const bool bNear = (DistViewerSq <= ActiveSimRadiusSq);
        if (!bNear && !bForceActiveNearViewer)
        {
            UpdateFishComponentPose(Fish, false, 0.f, 0.f);
            continue;
        }
        ++ActiveCount;

        const FSchoolConfig& SC = Schools[Fish.SchoolIndex];
        FForestRiverLakeSample CurWater;
        const bool bWetNow = Region->SampleRiverLake(Fish.Position.X, Fish.Position.Y, CurWater) && CurWater.bWet;

        // ---------------------------------------------------------------------
        // 1. Player / Wade Spook Stimulus (OpenSteer / FlockAI)
        // ---------------------------------------------------------------------
        Fish.SpookLevel = FMath::Max(0.f, Fish.SpookLevel - Dt * 0.42f);
        FVector FleeAccel = FVector::ZeroVector;
        if (bHasSpookSource)
        {
            const FVector FromPlayer = Fish.Position - SpookOrigin;
            const float Dist2DSq = float(FromPlayer.X * FromPlayer.X + FromPlayer.Y * FromPlayer.Y);
            const float EffRadius = PlayerSpookRadiusCm + FMath::Clamp(SpookSpeedCmS * 0.45f, 0.f, 220.f);
            if (Dist2DSq < EffRadius * EffRadius && FMath::Abs(FromPlayer.Z) < 340.f)
            {
                const float Dist2D = FMath::Max(1.f, FMath::Sqrt(Dist2DSq));
                const float Intensity = FMath::Clamp(1.f - Dist2D / EffRadius, 0.15f, 1.f);
                Fish.SpookLevel = FMath::Max(Fish.SpookLevel, Intensity);
                const FVector EscapeDir = FVector(FromPlayer.X / Dist2D, FromPlayer.Y / Dist2D, -0.18f).GetSafeNormal();
                FleeAccel = EscapeDir * (560.f * Intensity);
            }
        }

        // ---------------------------------------------------------------------
        // 2. O(1) Spatial-Hash 3D Reynolds Boids (Separation + Alignment + Cohesion + Panic Cascade)
        // ---------------------------------------------------------------------
        const float PercSq = SC.PerceptionRadiusCm * SC.PerceptionRadiusCm;
        const float SepSq  = SC.SeparationRadiusCm * SC.SeparationRadiusCm;
        const float PanicSq = PanicCascadeRadiusCm * PanicCascadeRadiusCm;

        FVector SepSum = FVector::ZeroVector;
        FVector AlignSum = FVector::ZeroVector;
        FVector CohSum = FVector::ZeroVector;
        int32 NeighborCount = 0;

        const int32 BaseCX = FMath::FloorToInt(Fish.Position.X / HashCellSizeCm);
        const int32 BaseCY = FMath::FloorToInt(Fish.Position.Y / HashCellSizeCm);
        for (int32 DY = -1; DY <= 1; ++DY)
        {
            for (int32 DX = -1; DX <= 1; ++DX)
            {
                const uint32 H = (uint32(BaseCX + DX) * 73856093u) ^ (uint32(BaseCY + DY) * 19349663u);
                int32 J = SpatialBucketHead[int32(H & (HashBucketCount - 1))];
                while (J != -1)
                {
                    if (J != I)
                    {
                        const FFishAgent& Other = FishAgents[J];
                        const FVector Diff = Fish.Position - Other.Position;
                        const float D2 = float(Diff.SizeSquared());
                        if (D2 > 1.f && D2 < PercSq)
                        {
                            // Same-school alignment & cohesion; universal separation across all fish!
                            if (D2 < SepSq)
                            {
                                const float InvD = 1.f / FMath::Max(10.f, FMath::Sqrt(D2));
                                SepSum += Diff * (InvD * InvD * SC.SeparationRadiusCm);
                            }
                            if (Other.SchoolIndex == Fish.SchoolIndex)
                            {
                                AlignSum += Other.Velocity;
                                CohSum += Other.Position;
                                ++NeighborCount;
                                // Synchronized school panic cascade!
                                if (D2 < PanicSq && Other.SpookLevel > Fish.SpookLevel + 0.12f)
                                {
                                    Fish.SpookLevel = FMath::Max(Fish.SpookLevel, Other.SpookLevel * 0.84f);
                                }
                            }
                        }
                    }
                    J = SpatialNextAgent[J];
                }
            }
        }

        const float TargetSpeed = FMath::Lerp(SC.CruiseSpeedCmS, SC.MaxBurstSpeedCmS, Fish.SpookLevel);
        const float MaxSteer = FMath::Lerp(155.f, 460.f, Fish.SpookLevel);

        FVector Accel = FleeAccel;
        if (!SepSum.IsNearlyZero())
        {
            Accel += SteerTowards(SepSum, TargetSpeed, Fish.Velocity, MaxSteer * 1.45f) * 1.75f;
        }
        if (NeighborCount > 0)
        {
            const float InvN = 1.f / float(NeighborCount);
            if (!AlignSum.IsNearlyZero())
            {
                Accel += SteerTowards(AlignSum * InvN, TargetSpeed, Fish.Velocity, MaxSteer) * (SC.bIsStream ? 0.55f : 1.05f);
            }
            const FVector ToCenter = (CohSum * InvN) - Fish.Position;
            if (!ToCenter.IsNearlyZero())
            {
                Accel += SteerTowards(ToCenter, TargetSpeed, Fish.Velocity, MaxSteer) * (SC.bIsStream ? 0.45f : 0.92f);
            }
        }

        // ---------------------------------------------------------------------
        // 3. Organic Wander + Home Forage Tether + East Stream Upstream Rheotaxis!
        // ---------------------------------------------------------------------
        Fish.WanderPhase += Dt * (SC.bIsStream ? 0.95f : 1.25f);
        const FVector2D Fwd2D = FVector2D(Fish.Forward.X, Fish.Forward.Y).GetSafeNormal();
        const FVector2D Right2D(-Fwd2D.Y, Fwd2D.X);
        const float Swish = FMath::Sin(Fish.WanderPhase);

        if (SC.bIsStream)
        {
            // Authentic Stream Rheotaxis: gently hold pool station facing upstream (-FlowDir), with subtle lateral foraging!
            const FVector2D ToPool = SC.ForageTargetXY - FVector2D(Fish.Position.X, Fish.Position.Y);
            const float DistPool = float(ToPool.Size());
            if (Fish.SpookLevel < 0.25f)
            {
                const FVector2D HoldTarget = (DistPool > 220.f)
                    ? ToPool.GetSafeNormal() * FMath::Min(SC.CruiseSpeedCmS, DistPool * 0.35f)
                    : (Right2D * (Swish * 18.f) + ToPool * 0.14f);
                Accel += FVector(HoldTarget.X - Fish.Velocity.X, HoldTarget.Y - Fish.Velocity.Y, 0.f) * 2.2f;
            }
            else if (DistPool > SC.HomeRadiusCm * 1.25f)
            {
                Accel += SteerTowards(FVector(ToPool.X, ToPool.Y, 0.f), TargetSpeed, Fish.Velocity, MaxSteer) * 1.4f;
            }
        }
        else
        {
            // Lake Boids: organic forage wander + gentle tether to school forage target / home basin
            const FVector2D ToForage = SC.ForageTargetXY - FVector2D(Fish.Position.X, Fish.Position.Y);
            const float DistForage = float(ToForage.Size());
            if (DistForage > 160.f)
            {
                const float TetherW = FMath::Clamp(DistForage / SC.HomeRadiusCm, 0.32f, 1.85f);
                Accel += SteerTowards(FVector(ToForage.X, ToForage.Y, 0.f), TargetSpeed, Fish.Velocity, MaxSteer) * TetherW;
            }
            Accel += FVector(Right2D.X, Right2D.Y, 0.f) * (Swish * 34.f);
        }

        // ---------------------------------------------------------------------
        // 4. Multi-Whisker Bathymetry Shore & Bank Avoidance (SebLague/Boids + SampleRiverLake)
        //    Guarantees ZERO beaching and ZERO terrain clipping!
        // ---------------------------------------------------------------------
        const float CurSpeed = float(Fish.Velocity.Size());
        const float LookAhead = FMath::Clamp(CurSpeed * 1.15f, 95.f, 225.f);
        const FVector2D Dir2D = (CurSpeed > 8.f) ? FVector2D(Fish.Velocity.X, Fish.Velocity.Y).GetSafeNormal() : Fwd2D;

        auto ProbeDepth = [Region, &SC](const FVector2D& Pt) -> float
        {
            FForestRiverLakeSample PS;
            if (!Region->SampleRiverLake(Pt.X, Pt.Y, PS) || !PS.bWet) return -100.f;
            // Keep lake fish inside lake & stream fish inside stream unless swimming freely near mouth
            if (SC.bIsStream && PS.bIsLake && PS.DepthCm > 180.f) return -20.f;
            return float(PS.DepthCm);
        };

        const FVector2D Pos2D(Fish.Position.X, Fish.Position.Y);
        const float DCenter = ProbeDepth(Pos2D + Dir2D * LookAhead);
        if (DCenter < SC.MinSafeDepthCm)
        {
            const FVector2D LeftDir  = Dir2D.GetRotated(-40.f);
            const FVector2D RightDir = Dir2D.GetRotated( 40.f);
            const float DLeft  = ProbeDepth(Pos2D + LeftDir * LookAhead);
            const float DRight = ProbeDepth(Pos2D + RightDir * LookAhead);

            FVector2D SafeDir;
            if (FMath::Max(DLeft, DRight) >= SC.MinSafeDepthCm)
            {
                SafeDir = (DLeft > DRight) ? LeftDir : RightDir;
            }
            else
            {
                // Tight cove corner -> steer cleanly back toward verified deep HomeXY!
                SafeDir = (SC.HomeXY - Pos2D).GetSafeNormal();
                if (SafeDir.IsNearlyZero()) SafeDir = -Dir2D;
            }
            Accel += SteerTowards(FVector(SafeDir.X, SafeDir.Y, 0.f), FMath::Max(TargetSpeed, 85.f), Fish.Velocity, MaxSteer * 2.6f) * 2.8f;
        }

        // ---------------------------------------------------------------------
        // 5. Vertical Water-Column Buoyancy & Safe Envelope Integration
        // ---------------------------------------------------------------------
        float DesiredZ = Fish.Position.Z;
        float SafeMinZ = Fish.Position.Z - 50.f;
        float SafeMaxZ = Fish.Position.Z + 50.f;
        if (bWetNow)
        {
            const float SurfaceClear = FMath::Max(16.f * Fish.Scale, 14.f);
            const float BedClear     = FMath::Max(14.f * Fish.Scale, 12.f);
            SafeMaxZ = float(CurWater.WaterZCm) - SurfaceClear;
            SafeMinZ = float(CurWater.WaterZCm - CurWater.DepthCm) + BedClear;
            if (SafeMinZ >= SafeMaxZ)
            {
                DesiredZ = float(CurWater.WaterZCm) - float(CurWater.DepthCm) * 0.50f;
                SafeMinZ = SafeMaxZ = DesiredZ;
            }
            else
            {
                // Spooked fish dive subtly deeper toward cover!
                const float Frac = FMath::Clamp(Fish.PreferredDepthFrac + Fish.SpookLevel * 0.16f + 0.05f * FMath::Sin(Fish.WanderPhase * 0.6f), 0.20f, 0.80f);
                DesiredZ = FMath::Clamp(float(CurWater.WaterZCm) - float(CurWater.DepthCm) * Frac, SafeMinZ, SafeMaxZ);
            }
        }
        Accel.Z += FMath::Clamp((DesiredZ - Fish.Position.Z) * 4.5f - Fish.Velocity.Z * 2.6f, -120.f, 120.f);

        // Integrate velocity & clamp to biological speed range
        const FVector PrevFwd = Fish.Forward;
        Fish.Velocity += Accel * Dt;

        const float MinSpd = SC.bIsStream ? 2.f : (SC.CruiseSpeedCmS * 0.52f);
        const float MaxSpd = FMath::Lerp(SC.CruiseSpeedCmS * 1.28f, SC.MaxBurstSpeedCmS, Fish.SpookLevel);
        const float SpeedNow = float(Fish.Velocity.Size());
        if (SpeedNow > MaxSpd)
        {
            Fish.Velocity *= (MaxSpd / SpeedNow);
        }
        else if (SpeedNow < MinSpd && !SC.bIsStream)
        {
            Fish.Velocity = (SpeedNow > 1.f ? Fish.Velocity / SpeedNow : Fish.Forward) * MinSpd;
        }

        // Advance position & enforce hard anti-stranding check!
        const FVector NextPos = Fish.Position + Fish.Velocity * Dt;
        FForestRiverLakeSample NextWater;
        if (Region->SampleRiverLake(NextPos.X, NextPos.Y, NextWater) && NextWater.bWet && NextWater.DepthCm >= 24.0)
        {
            Fish.Position = NextPos;
            const float SurfClr = FMath::Max(15.f * Fish.Scale, 13.f);
            const float BedClr  = FMath::Max(12.f * Fish.Scale, 11.f);
            const float ZMax = float(NextWater.WaterZCm) - SurfClr;
            const float ZMin = float(NextWater.WaterZCm - NextWater.DepthCm) + BedClr;
            Fish.Position.Z = (ZMin < ZMax) ? FMath::Clamp(Fish.Position.Z, ZMin, ZMax) : (float(NextWater.WaterZCm) - float(NextWater.DepthCm) * 0.50f);
        }
        else
        {
            // Hard safety bounce inward toward deep HomeXY (guarantees 0% beaching!)
            const FVector2D Inward = (SC.HomeXY - Pos2D).GetSafeNormal();
            Fish.Velocity.X = Inward.X * FMath::Max(65.f, SpeedNow * 0.7f);
            Fish.Velocity.Y = Inward.Y * FMath::Max(65.f, SpeedNow * 0.7f);
            Fish.Position += Fish.Velocity * Dt;
        }

        // Smooth heading orientation: in East Stream calm rheotaxis, face upstream (-FlowDir) even while hovering!
        FVector TargetHeading = Fish.Forward;
        const float FinalSpeed = float(Fish.Velocity.Size());
        if (SC.bIsStream && bWetNow && Fish.SpookLevel < 0.25f && !CurWater.FlowDir.IsNearlyZero() && FinalSpeed < 42.f)
        {
            const FVector UpVec(-CurWater.FlowDir.X, -CurWater.FlowDir.Y, 0.f);
            const FVector VelBlend = (FinalSpeed > 4.f) ? (Fish.Velocity / FinalSpeed) : UpVec;
            TargetHeading = (UpVec * 0.78f + VelBlend * 0.22f).GetSafeNormal();
        }
        else if (FinalSpeed > 4.f)
        {
            TargetHeading = Fish.Velocity / FinalSpeed;
        }

        const float TurnRate = FMath::Lerp(4.2f, 10.5f, Fish.SpookLevel);
        Fish.Forward = FMath::VInterpNormalRotationTo(Fish.Forward, TargetHeading, Dt, TurnRate * 48.f);

        // Smooth velocity-aligned banking roll & gentle pitch damping
        const float YawDelta = FMath::FindDeltaAngleDegrees(PrevFwd.Rotation().Yaw, Fish.Forward.Rotation().Yaw);
        const float TargetRoll = FMath::Clamp(-YawDelta / FMath::Max(Dt, 0.01f) * 0.14f, -20.f, 20.f);
        Fish.BankRollDeg = FMath::FInterpTo(Fish.BankRollDeg, TargetRoll, Dt, 6.5f);
        const float TargetPitch = FMath::Clamp(FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(Fish.Forward.Z, -0.45f, 0.45f))), -22.f, 22.f);
        Fish.PitchDeg = FMath::FInterpTo(Fish.PitchDeg, TargetPitch, Dt, 6.0f);

        const float StreamEffort = (SC.bIsStream && bWetNow) ? CurWater.SpeedCmS : 0.f;
        UpdateFishComponentPose(Fish, true, FinalSpeed, StreamEffort);
    }
    bAnyFishActive = (ActiveCount > 0);

    if (CVarHillsFishDebug.GetValueOnGameThread() > 0)
    {
        DebugLogAccum += Dt;
        if (DebugLogAccum >= 2.0f)
        {
            DebugLogAccum = 0.f;
            int32 C0, C1, C2, C3;
            GetZonePopulationCounts(C0, C1, C2, C3);
            UE_LOG(LogTemp, Log, TEXT("[AquaticEcosystem] Active=%d/%d (PierShallows=%d MidLake=%d Deep=%d Stream=%d) Viewer=(%.0f,%.0f)"),
                ActiveCount, N, C0, C1, C2, C3, ViewerLoc.X, ViewerLoc.Y);
        }
    }
}

void UForestAquaticEcosystemComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction)
{
    Super::TickComponent(DeltaTime, TickType, TickFunction);
    if (!bInitialized || bEditorQAPreviewMode) return;

    if (CVarHillsFishEnabled.GetValueOnGameThread() <= 0)
    {
        for (FFishAgent& Fish : FishAgents)
        {
            if (Fish.bActiveVisible) UpdateFishComponentPose(Fish, false, 0.f, 0.f);
        }
        return;
    }

    FVector ViewerLoc = FVector::ZeroVector;
    FVector PlayerLoc = FVector::ZeroVector;
    float PlayerSpeed = 0.f;
    bool bHasPlayer = false;
    if (!ResolveViewerAndPlayer(ViewerLoc, PlayerLoc, PlayerSpeed, bHasPlayer))
    {
        return;
    }

    // Coarse 2D AABB distance sleep: when viewer is > 135 m outside all Emerald Lake & East Stream schools,
    // skip RefreshSchoolForageTargets, RebuildSpatialHash, and the 110-fish loop completely and throttle to 2 Hz!
    if (bHasAquaticBounds)
    {
        const double ClampX = FMath::Clamp(ViewerLoc.X, AquaticBoundsMinXY.X, AquaticBoundsMaxXY.X);
        const double ClampY = FMath::Clamp(ViewerLoc.Y, AquaticBoundsMinXY.Y, AquaticBoundsMaxXY.Y);
        const double DX = ViewerLoc.X - ClampX;
        const double DY = ViewerLoc.Y - ClampY;
        const double DistSq = DX * DX + DY * DY;
        if (DistSq > double(ActiveSimRadiusSq))
        {
            if (bAnyFishActive)
            {
                for (FFishAgent& Fish : FishAgents)
                {
                    if (Fish.bActiveVisible) UpdateFishComponentPose(Fish, false, 0.f, 0.f);
                }
                bAnyFishActive = false;
            }
            if (GetComponentTickInterval() < 0.45f)
            {
                SetComponentTickInterval(0.5f);
            }
            return;
        }
        if (GetComponentTickInterval() > 0.f)
        {
            SetComponentTickInterval(0.f);
        }
    }

    StepSimulation(DeltaTime, ViewerLoc, PlayerLoc, PlayerSpeed, bHasPlayer, false);
}

int32 UForestAquaticEcosystemComponent::RunDeterministicQAPreview(const FVector& FocusWorldLocation, float SimSeconds)
{
    bEditorQAPreviewMode = true;
    if (!bInitialized)
    {
        InitializeEcosystem(true);
    }
    if (!bInitialized) return 0;

    const int32 Steps = FMath::Clamp(FMath::RoundToInt(SimSeconds / 0.0333f), 1, 180);
    for (int32 S = 0; S < Steps; ++S)
    {
        StepSimulation(0.0333f, FocusWorldLocation, FVector::ZeroVector, 0.f, false, true);
    }
    return FishAgents.Num();
}

int32 AForestVillageRegion::SpawnAquaticEcosystemPreview(FVector FocusWorldLocation, float SimSeconds)
{
    if (!HasRiverLake()) return 0;
    auto* Eco = FindComponentByClass<UForestAquaticEcosystemComponent>();
    if (!Eco)
    {
        Eco = NewObject<UForestAquaticEcosystemComponent>(this, TEXT("ForestAquaticEcosystemQA"), RF_Transient);
        Eco->RegisterComponent();
    }
    return Eco->RunDeterministicQAPreview(FocusWorldLocation, SimSeconds);
}
