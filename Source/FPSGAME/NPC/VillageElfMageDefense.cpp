#include "VillageElfMage.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "../Building/ColdSteelDoubleDoor.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/MonsterCoreStats.h"
#include "../Skills/FireMagicArea.h"
#include "../Skills/FireTornadoPath.h"
#include "../Skills/FPSFireballProjectile.h"
#include "../Skills/FPSFireTornado.h"
#include "../Skills/FPSMeteorStrike.h"
#include "../Skills/MagicOcclusion.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Weapons/ThermalTargetSubsystem.h"
#include "../WorldGeneration/HillsNightRaidSubsystem.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "../WorldGeneration/VillageDefenseSection.h"

#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Scalability.h"

namespace ElfMageBalconyNav
{
    // Verified zero-overlap 2F Executive Office <-> W2M French Balcony Doorway waypoints (Magic Shop local cm, feet Z=370).
    // Once outside W2M (BalconyDoorS = 764 cm), the Archmage moves freely along a continuous 12.16 m L-Balcony spline!
    enum EOfficeNode : int32
    {
        Desk = 0,        // (82, 106, 370)   — 2F Executive Office desk station (Yaw +100)
        OfficeAisle = 1, // (-65, 310, 370)  — Clear corridor south of desk, north of salon
        DoorInside = 2,  // (-348, 404, 370) — Directly inside W2M French Balcony double doors
        DoorThresh = 3,  // (-428, 404, 370) — Exact center of W2M doorway
        BalcDoorOut = 4, // (-504, 404, 370) — Directly outside W2M on West balcony (S = 764 cm)
        OfficeCount = 5
    };

    static const FVector OfficeLocalFeet[OfficeCount] = {
        FVector(  82.0,  106.0, 370.0), // Desk
        FVector( -65.0,  310.0, 370.0), // OfficeAisle
        FVector(-348.0,  404.0, 370.0), // DoorInside
        FVector(-428.0,  404.0, 370.0), // DoorThresh
        FVector(-504.0,  404.0, 370.0), // BalcDoorOut (S = 764)
    };

    // Continuous 12.16 m L-Balcony centerline (54..64 cm clear of walls & 103 cm balustrade posts everywhere!):
    //   North Wing: S in [0, 298]    -> X = -206 - S, Y = -62, Z = 370 (NE rail at X=-146, 60 cm margin)
    //   NW Corner:  S = 298          -> Smooth 36 cm quadratic Bezier fillet around (-504, -62)
    //   West Wing:  S in [298, 1216] -> X = -504, Y = -62 + (S - 298), Z = 370 (SW rail at Y=916, 60 cm margin)
    constexpr float DeckZ = 370.0f;
    constexpr float NorthStartX = -206.0f;
    constexpr float WestCenterX = -504.0f;
    constexpr float NorthCenterY = -62.0f;
    constexpr float CornerS = 298.0f;          // (-206) - (-504) = 298 cm
    constexpr float CornerFilletHalf = 36.0f;  // Smooth corner rounding in S in [262, 334]
    constexpr float MaxBalconyS = 1216.0f;     // West Wing runs from Y=-62 to Y=+856 (918 cm)
    constexpr float BalconyDoorS = 764.0f;     // W2M doorway center at Y=+404 -> 298 + (404 - (-62)) = 764 cm

    FVector DragonFluidCenter(const FVector& Origin, const FQuat& Rotation, float Range)
    {
        return Origin + Rotation.GetForwardVector() * (FMath::Max(Range, 500.f) * 0.46f);
    }

    void ConfigureDragonFX(UNiagaraComponent* FX, float Radius, float ArcDegrees)
    {
        const float VisualRange = FMath::Max(Radius, 500.f);
        const FVector Domain(VisualRange * 1.2f + 160.f, VisualRange * 1.55f + 160.f, VisualRange * 0.65f + 200.f);
        const int32 Resolution = 88;
        FX->SetVariableVec3(TEXT("User.WorldSpaceSize"), Domain);
        FX->SetVariableInt(TEXT("User.ResolutionMaxAxis"), Resolution);
        FX->SetVariableFloat(TEXT("User.CellSize"), static_cast<float>(Domain.GetMax()) / Resolution);
        FX->SetVariableBool(TEXT("User.DrawBounds"), false);
        FX->SetVariableFloat(TEXT("User.Range"), Radius);
        FX->SetVariableFloat(TEXT("User.HalfAngle"), FMath::DegreesToRadians(ArcDegrees * 0.5f));
        const FVector Bounds = Domain * 0.5f + FVector(64.f);
        FX->SetSystemFixedBounds(FBox(-Bounds, Bounds));
    }
}

void AVillageElfMage::ResolveShopContext()
{
    UWorld* World = GetWorld();
    if (!World) return;
    if (!MagicShopSite.IsValid())
    {
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            if (It->ActorHasTag(TEXT("VillageMagicShop.Site")))
            {
                MagicShopSite = *It;
                break;
            }
        }
    }
    if (!BalconyDoor.IsValid())
    {
        for (TActorIterator<AColdSteelDoubleDoor> It(World); It; ++It)
        {
            if (It->ActorHasTag(TEXT("VillageMagicShop.BalconyDoor")))
            {
                BalconyDoor = *It;
                break;
            }
        }
    }
}

FVector AVillageElfMage::OfficeNodeWorldLocation(int32 NodeIdx) const
{
    const int32 SafeIdx = FMath::Clamp(NodeIdx, 0, ElfMageBalconyNav::OfficeCount - 1);
    const FVector LocalCenter = ElfMageBalconyNav::OfficeLocalFeet[SafeIdx] + FVector(0., 0., CapsuleHalfHeight);
    if (const AActor* Site = MagicShopSite.Get())
    {
        return Site->GetActorTransform().TransformPosition(LocalCenter);
    }
    return GetActorLocation();
}

FVector AVillageElfMage::BalconyLocalFeetAtS(float S) const
{
    S = FMath::Clamp(S, 0.f, ElfMageBalconyNav::MaxBalconyS);
    const float F0 = ElfMageBalconyNav::CornerS - ElfMageBalconyNav::CornerFilletHalf;
    const float F1 = ElfMageBalconyNav::CornerS + ElfMageBalconyNav::CornerFilletHalf;
    if (S <= F0)
    {
        return FVector(ElfMageBalconyNav::NorthStartX - S, ElfMageBalconyNav::NorthCenterY, ElfMageBalconyNav::DeckZ);
    }
    if (S >= F1)
    {
        return FVector(ElfMageBalconyNav::WestCenterX, ElfMageBalconyNav::NorthCenterY + (S - ElfMageBalconyNav::CornerS), ElfMageBalconyNav::DeckZ);
    }
    // Smooth quadratic Bezier fillet around NW corner (-504, -62) -> zero sharp pivot & >= 53 cm clear of wall/post!
    const float T = (S - F0) / (F1 - F0);
    const float U = 1.f - T;
    const FVector P0(ElfMageBalconyNav::NorthStartX - F0, ElfMageBalconyNav::NorthCenterY, ElfMageBalconyNav::DeckZ);
    const FVector Pc(ElfMageBalconyNav::WestCenterX, ElfMageBalconyNav::NorthCenterY, ElfMageBalconyNav::DeckZ);
    const FVector P1(ElfMageBalconyNav::WestCenterX, ElfMageBalconyNav::NorthCenterY + ElfMageBalconyNav::CornerFilletHalf, ElfMageBalconyNav::DeckZ);
    return P0 * (U * U) + Pc * (2.f * U * T) + P1 * (T * T);
}

FVector AVillageElfMage::BalconyWorldAtS(float S) const
{
    const FVector LocalCenter = BalconyLocalFeetAtS(S) + FVector(0., 0., CapsuleHalfHeight);
    if (const AActor* Site = MagicShopSite.Get())
    {
        return Site->GetActorTransform().TransformPosition(LocalCenter);
    }
    return GetActorLocation();
}

FVector AVillageElfMage::BalconyOutwardNormalAtS(float S) const
{
    S = FMath::Clamp(S, 0.f, ElfMageBalconyNav::MaxBalconyS);
    const float F0 = ElfMageBalconyNav::CornerS - ElfMageBalconyNav::CornerFilletHalf;
    const float F1 = ElfMageBalconyNav::CornerS + ElfMageBalconyNav::CornerFilletHalf;
    FVector LocalN(0., -1., 0.);
    if (S >= F1)
    {
        LocalN = FVector(-1., 0., 0.);
    }
    else if (S > F0)
    {
        const float T = (S - F0) / (F1 - F0);
        LocalN = FMath::Lerp(FVector(0., -1., 0.), FVector(-1., 0., 0.), T).GetSafeNormal();
    }
    if (const AActor* Site = MagicShopSite.Get())
    {
        return Site->GetActorTransform().TransformVectorNoScale(LocalN).GetSafeNormal2D();
    }
    return LocalN;
}

float AVillageElfMage::ComputeAimPitchToward(const FVector& TargetWorldPos) const
{
    const FVector Delta = TargetWorldPos - GetPawnViewLocation();
    const double Horiz = FMath::Max(1.0, Delta.Size2D());
    const float RawPitch = static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(Delta.Z, Horiz)));
    return FMath::Clamp(RawPitch, -42.f, 24.f);
}

bool AVillageElfMage::IsBalconyDoorClear() const
{
    const AColdSteelDoubleDoor* Door = BalconyDoor.Get();
    if (!IsValid(Door) || !Door->IsRepairAvailable()) return true;
    return Door->IsDoorSwingClear();
}

void AVillageElfMage::StartMoveToBalconyS(float TargetS, EElfMageDefenseState MoveState)
{
    GoalBalconyS = FMath::Clamp(TargetS, 0.f, ElfMageBalconyNav::MaxBalconyS);
    OfficePath.Reset();
    OfficePathCursor = 0;

    if (!bOnBalcony)
    {
        // Route cleanly from current 2F office node through W2M French balcony doorway onto S = 764 cm!
        for (int32 Node = FMath::Clamp(OfficeNodeIndex + 1, 1, ElfMageBalconyNav::BalcDoorOut);
             Node <= ElfMageBalconyNav::BalcDoorOut; ++Node)
        {
            OfficePath.Add(Node);
        }
    }
    SetDefenseState(MoveState, EElfMageFireSpell::None, 0.5f);
}

void AVillageElfMage::StartReturnToDesk()
{
    GoalBalconyS = ElfMageBalconyNav::BalconyDoorS;
    OfficePath.Reset();
    OfficePathCursor = 0;

    const int32 StartIdx = bOnBalcony ? ElfMageBalconyNav::DoorThresh : FMath::Max(0, OfficeNodeIndex - 1);
    for (int32 Node = StartIdx; Node >= ElfMageBalconyNav::Desk; --Node)
    {
        OfficePath.Add(Node);
    }
    SetDefenseState(EElfMageDefenseState::ReturningToDesk, EElfMageFireSpell::None, 0.5f);
}

void AVillageElfMage::SetBalconyDoorOpen(bool bOpen)
{
    if (!HasAuthority()) return;
    ResolveShopContext();
    AColdSteelDoubleDoor* Door = BalconyDoor.Get();
    if (!IsValid(Door) || !Door->IsRepairAvailable()) return;

    if (!bOpen && bBalconyDoorOpenedByMage)
    {
        // Never shut the balcony door on a player who is currently standing on the 2F balcony!
        if (const AActor* Site = MagicShopSite.Get(); GetWorld())
        {
            const FTransform InvSite = Site->GetActorTransform().Inverse();
            for (auto It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
            {
                const APawn* P = It->Get() ? It->Get()->GetPawn() : nullptr;
                if (!P) continue;
                const FVector Local = InvSite.TransformPosition(P->GetActorLocation());
                if (Local.Z > 320. && (Local.X < -420. || Local.Y < 8.))
                {
                    return;
                }
            }
        }
        Door->SetDoorOpenAuto(false, -1.f, true);
        bBalconyDoorOpenedByMage = false;
    }
    else if (bOpen)
    {
        // Inward sign -1.f swings both French leaves cleanly into the wide-open 2F salon, keeping the balcony deck 100% clear!
        if (Door->SetDoorOpenAuto(true, -1.f, true))
        {
            bBalconyDoorOpenedByMage = true;
        }
    }
}

void AVillageElfMage::SetDefenseState(EElfMageDefenseState NewState, EElfMageFireSpell Spell, float DurationSec)
{
    const bool bChanged = (DefenseState != NewState) || (ActiveSpell != Spell);
    DefenseState = NewState;
    ActiveSpell = Spell;
    DefenseStateDuration = FMath::Max(0.10f, DurationSec);
    if (GetWorld())
    {
        DefenseStateStartedAt = GetWorld()->GetGameState()
            ? GetWorld()->GetGameState()->GetServerWorldTimeSeconds()
            : GetWorld()->GetTimeSeconds();
    }
    StateTimer = 0.0;
    if (NewState != EElfMageDefenseState::MovingToBalcony
        && NewState != EElfMageDefenseState::Repositioning
        && NewState != EElfMageDefenseState::ReturningToDesk)
    {
        CurrentMoveSpeedCM = 0.f;
        RepMoveSpeed = 0.f;
    }
    if (bChanged && HasAuthority())
    {
        ForceNetUpdate();
    }
    UpdateTickAndNetCadence();
    RefreshDefensePresentation(false);
}

void AVillageElfMage::TurnSmoothlyToward(const FVector& TargetWorldPos, float DeltaSeconds, float TurnRateDeg)
{
    const FVector Delta = (TargetWorldPos - GetActorLocation()).GetSafeNormal2D();
    if (Delta.IsNearlyZero()) return;
    const FRotator Desired(0.f, Delta.Rotation().Yaw, 0.f);
    const FRotator Next = FMath::RInterpConstantTo(GetActorRotation(), Desired, DeltaSeconds, TurnRateDeg);
    SetActorRotation(Next);
}

bool AVillageElfMage::StepMovement(float DeltaSeconds, float MaxSpeedCM)
{
    const bool bReturning = (DefenseState == EElfMageDefenseState::ReturningToDesk);

    // Phase A: Moving continuously along the 12.16 m L-Balcony spline!
    if (bOnBalcony)
    {
        const float TargetS = bReturning ? ElfMageBalconyNav::BalconyDoorS : GoalBalconyS;
        const float Diff = TargetS - CurrentBalconyS;
        const float AbsDiff = FMath::Abs(Diff);

        if (AbsDiff <= 6.f)
        {
            CurrentBalconyS = TargetS;
            SetActorLocation(BalconyWorldAtS(CurrentBalconyS), false, nullptr, ETeleportType::None);
            if (bReturning)
            {
                // Reached W2M doorway on balcony -> open French doors and wait until leaves swing clear!
                SetBalconyDoorOpen(true);
                if (!IsBalconyDoorClear())
                {
                    CurrentMoveSpeedCM = FMath::FInterpTo(CurrentMoveSpeedCM, 0.f, DeltaSeconds, 12.f);
                    RepMoveSpeed = CurrentMoveSpeedCM;
                    TurnSmoothlyToward(OfficeNodeWorldLocation(ElfMageBalconyNav::DoorThresh), DeltaSeconds, 420.f);
                    return false;
                }
                bOnBalcony = false;
                OfficeNodeIndex = ElfMageBalconyNav::BalcDoorOut;
                return OfficePath.IsEmpty();
            }
            CurrentMoveSpeedCM = 0.f;
            RepMoveSpeed = 0.f;
            CastsSinceReposition = 0;
            return true;
        }

        // Smooth human accel/decel speed ramp (slows gracefully into firing stance over last 110 cm!)
        const float DecelScale = FMath::Clamp(AbsDiff / 110.f, 0.35f, 1.f);
        const float DesiredSpeed = MaxSpeedCM * DecelScale;
        CurrentMoveSpeedCM = FMath::FInterpTo(CurrentMoveSpeedCM, DesiredSpeed, DeltaSeconds, 7.5f);
        RepMoveSpeed = CurrentMoveSpeedCM;

        const float StepS = FMath::Min(AbsDiff, FMath::Max(1.f, CurrentMoveSpeedCM * DeltaSeconds));
        const float PrevS = CurrentBalconyS;
        CurrentBalconyS += FMath::Sign(Diff) * StepS;
        const FVector NextWorld = BalconyWorldAtS(CurrentBalconyS);
        SetActorLocation(NextWorld, false, nullptr, ETeleportType::None);

        // Smooth facing: look along walking tangent, then smoothly pre-turn toward combat target over final 85 cm!
        const FVector LookAheadWorld = BalconyWorldAtS(CurrentBalconyS + FMath::Sign(Diff) * 35.f);
        if (!bReturning && AbsDiff < 85.f && CurrentTarget.IsValid())
        {
            TurnSmoothlyToward(CurrentTarget->GetActorLocation(), DeltaSeconds, 460.f);
            RepAimPitchDeg = FMath::FInterpTo(RepAimPitchDeg, ComputeAimPitchToward(CurrentTarget->GetActorLocation()), DeltaSeconds, 6.f);
        }
        else if (FVector::DistSquared2D(NextWorld, LookAheadWorld) > 4.0)
        {
            TurnSmoothlyToward(LookAheadWorld, DeltaSeconds, 520.f);
            RepAimPitchDeg = FMath::FInterpTo(RepAimPitchDeg, CurrentTarget.IsValid() ? ComputeAimPitchToward(CurrentTarget->GetActorLocation()) * 0.45f : 0.f, DeltaSeconds, 5.f);
        }
        else if (FMath::Abs(CurrentBalconyS - PrevS) > 0.1f)
        {
            TurnSmoothlyToward(BalconyWorldAtS(TargetS), DeltaSeconds, 520.f);
        }
        return false;
    }

    // Phase B: Moving through 2F Executive Office <-> W2M French Balcony Doorway
    if (!OfficePath.IsValidIndex(OfficePathCursor))
    {
        CurrentMoveSpeedCM = 0.f;
        RepMoveSpeed = 0.f;
        return true;
    }

    const int32 NextNode = OfficePath[OfficePathCursor];
    if (NextNode == ElfMageBalconyNav::DoorThresh || NextNode == ElfMageBalconyNav::DoorInside)
    {
        SetBalconyDoorOpen(true);
        if (NextNode == ElfMageBalconyNav::DoorThresh && !IsBalconyDoorClear())
        {
            // Pause briefly right inside doorway until both French leaves swing open!
            CurrentMoveSpeedCM = FMath::FInterpTo(CurrentMoveSpeedCM, 0.f, DeltaSeconds, 12.f);
            RepMoveSpeed = CurrentMoveSpeedCM;
            TurnSmoothlyToward(OfficeNodeWorldLocation(NextNode), DeltaSeconds, 420.f);
            return false;
        }
    }

    const FVector TargetLoc = OfficeNodeWorldLocation(NextNode);
    const FVector CurLoc = GetActorLocation();
    const FVector ToTarget = TargetLoc - CurLoc;
    const float Dist = ToTarget.Size();

    CurrentMoveSpeedCM = FMath::FInterpTo(CurrentMoveSpeedCM, MaxSpeedCM, DeltaSeconds, 8.f);
    RepMoveSpeed = CurrentMoveSpeedCM;
    const float Step = FMath::Max(1.f, CurrentMoveSpeedCM * DeltaSeconds);

    TurnSmoothlyToward(TargetLoc, DeltaSeconds, 540.f);

    if (Dist <= Step + 4.f)
    {
        SetActorLocation(TargetLoc, false, nullptr, ETeleportType::None);
        OfficeNodeIndex = NextNode;
        ++OfficePathCursor;
        if (!bReturning && NextNode == ElfMageBalconyNav::BalcDoorOut)
        {
            // Seamless handoff onto continuous L-Balcony spline at S = 764 cm!
            bOnBalcony = true;
            CurrentBalconyS = ElfMageBalconyNav::BalconyDoorS;
            return FMath::Abs(GoalBalconyS - CurrentBalconyS) <= 6.f;
        }
        if (!OfficePath.IsValidIndex(OfficePathCursor))
        {
            CurrentMoveSpeedCM = 0.f;
            RepMoveSpeed = 0.f;
            return true;
        }
        return false;
    }

    const FVector NextLoc = CurLoc + (ToTarget / Dist) * Step;
    SetActorLocation(NextLoc, false, nullptr, ETeleportType::None);
    return false;
}

bool AVillageElfMage::EvaluateDefenseAlert(TArray<AActor*>& OutHostiles, bool& bOutWallBreached) const
{
    OutHostiles.Reset();
    bOutWallBreached = false;
    UWorld* World = GetWorld();
    if (!World) return false;

    const FVector ShopOrigin = MagicShopSite.IsValid() ? MagicShopSite->GetActorLocation() : GetActorLocation();

    // 1. Check if ANY perimeter village wall or gate has been breached (Health <= 0 / NeedsRepair)
    const ATemperateHillsWorld* Hills = nullptr;
    for (TActorIterator<ATemperateHillsWorld> It(World); It; ++It)
    {
        if (It->IsForestVillage() || It->GetVillageSite().bPlaced)
        {
            Hills = *It;
            break;
        }
    }
    for (TActorIterator<AVillageDefenseSection> It(World); It; ++It)
    {
        const AVillageDefenseSection* Sec = *It;
        if (!IsValid(Sec) || Sec->GetFortificationKind() == EVillageFortificationKind::None) continue;
        if (Sec->NeedsRepair())
        {
            bOutWallBreached = true;
            break;
        }
    }

    // 2. Scan all living hostile monsters within Village alert range
    const float MaxScanSq = FMath::Square(ElfMageProfile::BreachAlertScanRadiusCM);
    const float IntrusionSq = FMath::Square(ElfMageProfile::VillageIntrusionRadiusCM);
    bool bEnemyInsideVillage = false;

    for (TActorIterator<AActor> It(World); It; ++It)
    {
        AActor* Candidate = *It;
        if (!IsValid(Candidate) || Candidate == this) continue;
        if (Candidate->ActorHasTag(TEXT("Friendly")) || Candidate->ActorHasTag(TEXT("Wildlife"))) continue;
        if (RangedAttackQuery::IsFriendlyUnit(this, Candidate)) continue;
        const UMonsterCombatComponent* Combat = Candidate->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) continue;

        const float DistSq = FVector::DistSquared2D(ShopOrigin, Candidate->GetActorLocation());
        if (DistSq > MaxScanSq) continue;

        OutHostiles.Add(Candidate);

        if (DistSq <= IntrusionSq)
        {
            bEnemyInsideVillage = true;
        }
        else if (Hills && Hills->GetVillageSite().bPlaced)
        {
            const auto& Site = Hills->GetVillageSite();
            const FVector2D Local = Site.Local(Candidate->GetActorLocation().X, Candidate->GetActorLocation().Y);
            const FVector2D HalfWall = Site.WallHalfSize();
            if (FMath::Abs(Local.X) <= HalfWall.X + 450. && FMath::Abs(Local.Y) <= HalfWall.Y + 450.)
            {
                bEnemyInsideVillage = true;
            }
        }
    }

    if (OutHostiles.IsEmpty()) return false;

    // Alert triggers whenever:
    //  (a) A village wall/gate is breached and hostile monsters are attacking/approaching, OR
    //  (b) Hostile monsters have breached into the village courtyard / Magic Shop spell perimeter!
    return bOutWallBreached || bEnemyInsideVillage;
}

bool AVillageElfMage::HasLineOfSightFrom(const FVector& EyePos, AActor* Target) const
{
    if (!IsValid(Target) || !GetWorld()) return false;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ElfMageLOS), false, this);
    Query.AddIgnoredActor(Target);
    if (BalconyDoor.IsValid()) Query.AddIgnoredActor(BalconyDoor.Get());

    FVector Aim = Target->GetActorLocation() + FVector(0., 0., 32.);
    if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>())
    {
        Aim = Cap->GetComponentLocation() + FVector(0., 0., Cap->GetScaledCapsuleHalfHeight() * 0.25f);
    }
    FHitResult Hit;
    return !FireMagic::TraceSurface(const_cast<AVillageElfMage*>(this), EyePos, Aim, Hit, true);
}

float AVillageElfMage::ChooseBestBalconyS(const TArray<AActor*>& Hostiles, bool bPreferFreshAngle) const
{
    if (Hostiles.IsEmpty()) return ElfMageBalconyNav::CornerS;

    // Identify primary/closest hostile threat to drive projection & Dragon Breath pursuit
    AActor* Closest = Hostiles[0];
    float BestDistSq = FVector::DistSquared(GetActorLocation(), Closest->GetActorLocation());
    for (AActor* H : Hostiles)
    {
        const float D = FVector::DistSquared(GetActorLocation(), H->GetActorLocation());
        if (D < BestDistSq)
        {
            BestDistSq = D;
            Closest = H;
        }
    }

    // Build 19 fine-grained continuous candidate S positions along the full 12.16 m L-Balcony:
    //  - 17 evenly spaced rail stations every 76 cm (covering NE tip -> NW Corner -> full West Wing -> SW overlook!)
    //  - + exact perpendicular projections of the closest hostile onto both North Wing & West Wing!
    TArray<float, TInlineAllocator<24>> Candidates;
    constexpr int32 GridSteps = 16;
    for (int32 I = 0; I <= GridSteps; ++I)
    {
        Candidates.Add(ElfMageBalconyNav::MaxBalconyS * (static_cast<float>(I) / static_cast<float>(GridSteps)));
    }
    if (const AActor* Site = MagicShopSite.Get(); IsValid(Site) && IsValid(Closest))
    {
        const FVector LocalTgt = Site->GetActorTransform().InverseTransformPosition(Closest->GetActorLocation());
        const float NorthProj = FMath::Clamp(ElfMageBalconyNav::NorthStartX - static_cast<float>(LocalTgt.X), 0.f, ElfMageBalconyNav::CornerS);
        const float WestProj = FMath::Clamp(ElfMageBalconyNav::CornerS + (static_cast<float>(LocalTgt.Y) - ElfMageBalconyNav::NorthCenterY),
            ElfMageBalconyNav::CornerS, ElfMageBalconyNav::MaxBalconyS);
        Candidates.Add(NorthProj);
        Candidates.Add(WestProj);
    }

    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    const bool bDragonReady = (Now >= NextDragonBreathAt && Now >= NextHeavySpellAt);

    float BestS = bOnBalcony ? CurrentBalconyS : ElfMageBalconyNav::CornerS;
    float BestScore = -1e9f;

    for (const float CandS : Candidates)
    {
        const FVector BasePos = BalconyWorldAtS(CandS);
        const FVector RailOut = BalconyOutwardNormalAtS(CandS);
        // Sample LOS from realistic staff-cast height slightly outward toward balustrade!
        const FVector CastEye = BasePos + FVector(0., 0., 62.) + RailOut * 18.;

        int32 VisibleCount = 0;
        bool bSeesClosest = false;
        float BestOutwardDot = -1.f;
        for (AActor* H : Hostiles)
        {
            if (FVector::DistSquared(CastEye, H->GetActorLocation()) > FMath::Square(ElfMageProfile::SpellRangeFireballCM)) continue;
            if (HasLineOfSightFrom(CastEye, H))
            {
                ++VisibleCount;
                const FVector ToH = (H->GetActorLocation() - CastEye).GetSafeNormal2D();
                const float Dot = static_cast<float>(FVector::DotProduct(RailOut, ToH));
                if (H == Closest)
                {
                    bSeesClosest = true;
                    BestOutwardDot = Dot;
                }
                else if (!bSeesClosest && Dot > BestOutwardDot)
                {
                    BestOutwardDot = Dot;
                }
            }
        }

        const float DistToClosest = FVector::Distance(CastEye, Closest->GetActorLocation());
        const float TravelAlongRail = bOnBalcony ? FMath::Abs(CandS - CurrentBalconyS) : FMath::Abs(CandS - ElfMageBalconyNav::BalconyDoorS);

        // Prefer clear outward-facing firing arcs over the balustrade (avoids oblique wall/post skimming!)
        const float OutwardBonus = (BestOutwardDot > 0.25f) ? (BestOutwardDot * 280.f) : (BestOutwardDot * 140.f);
        const float DragonBonus = (bDragonReady && bSeesClosest && DistToClosest <= ElfMageProfile::SpellRangeDragonBreathCM) ? 420.f : 0.f;

        float Score = (bSeesClosest ? 1400.f : 0.f)
            + VisibleCount * 300.f
            + OutwardBonus
            + DragonBonus
            - DistToClosest * 0.16f
            - TravelAlongRail * 0.08f;

        // Post-cast tactical repositioning: gently reward gliding 1.2 m..3.8 m to a fresh clean firing angle
        // so the Archmage actively paces & flanks along the balcony rather than standing rooted to one plank!
        if (bPreferFreshAngle && VisibleCount > 0 && LastCastBalconyS >= 0.f)
        {
            const float ShiftFromLastCast = FMath::Abs(CandS - LastCastBalconyS);
            if (ShiftFromLastCast >= 115.f && ShiftFromLastCast <= 380.f)
            {
                Score += 240.f;
            }
            else if (ShiftFromLastCast < 70.f)
            {
                Score -= 140.f;
            }
        }
        else if (bOnBalcony && FMath::Abs(CandS - CurrentBalconyS) < 55.f)
        {
            // Light stability hysteresis while aiming so she never jitter-steps in place
            Score += 95.f;
        }

        if (Score > BestScore)
        {
            BestScore = Score;
            BestS = CandS;
        }
    }
    return BestS;
}

AActor* AVillageElfMage::SelectPrimaryTarget(const TArray<AActor*>& Hostiles, int32& OutClusterCount, FVector& OutClusterCenter) const
{
    OutClusterCount = 0;
    OutClusterCenter = FVector::ZeroVector;
    const FVector Eye = GetPawnViewLocation();

    AActor* BestTarget = nullptr;
    float BestScore = -1e9f;

    for (AActor* H : Hostiles)
    {
        if (!IsValid(H)) continue;
        const float Dist = FVector::Distance(Eye, H->GetActorLocation());
        if (Dist > ElfMageProfile::SpellRangeFireballCM) continue;
        if (!HasLineOfSightFrom(Eye, H)) continue;

        int32 Neighbors = 1;
        FVector ClusterSum = H->GetActorLocation();
        for (AActor* Other : Hostiles)
        {
            if (Other == H || !IsValid(Other)) continue;
            if (FVector::DistSquared2D(H->GetActorLocation(), Other->GetActorLocation()) <= FMath::Square(540.f))
            {
                ++Neighbors;
                ClusterSum += Other->GetActorLocation();
            }
        }

        FMonsterCoreStats MStats;
        const bool bHasStats = MonsterCoreStats::Get(H, MStats);
        const float RankBonus = (bHasStats && MStats.Rank >= EMonsterRank::Elite) ? 350.f : 0.f;
        const float Score = (ElfMageProfile::SpellRangeFireballCM - Dist) * 0.35f + Neighbors * 180.f + RankBonus;
        if (Score > BestScore)
        {
            BestScore = Score;
            BestTarget = H;
            OutClusterCount = Neighbors;
            OutClusterCenter = ClusterSum / static_cast<float>(Neighbors);
        }
    }
    return BestTarget;
}

bool AVillageElfMage::FindGroundBelow(const FVector& QueryPoint, FVector& OutPoint, FVector& OutNormal) const
{
    UWorld* World = GetWorld();
    if (!World) return false;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ElfMageGroundTrace), true, this);
    FHitResult Hit;
    const FVector Start = QueryPoint + FVector(0., 0., 260.);
    const FVector End = QueryPoint - FVector(0., 0., 900.);
    if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Query) && Hit.ImpactNormal.Z >= 0.45f)
    {
        OutPoint = Hit.ImpactPoint;
        OutNormal = Hit.ImpactNormal.GetSafeNormal();
        return true;
    }
    return false;
}

void AVillageElfMage::TickAuthorityDefense(float DeltaSeconds)
{
    UWorld* World = GetWorld();
    if (!World) return;
    const double Now = World->GetTimeSeconds();

    // Calm out-of-combat arcane health regeneration
    if (DefenseState == EElfMageDefenseState::AtDesk && Health < MaxHealth)
    {
        Health = FMath::Min(MaxHealth, Health + 14.f * DeltaSeconds);
    }

    // Active Flame Armor burning aura & expiration
    TickAuthorityFlameArmor(DeltaSeconds, Now);

    // Active Dragon Breath channeled damage
    if (DefenseState == EElfMageDefenseState::ChannelDragonBreath)
    {
        TickAuthorityDragonBreath(DeltaSeconds, Now);
        return;
    }

    StateTimer += DeltaSeconds;

    // Periodic threat & wall-breach assessment (2.2 Hz)
    TArray<AActor*> Hostiles;
    bool bWallBreached = false;
    bool bAlertActive = false;
    if (Now >= NextSituationScanAt)
    {
        NextSituationScanAt = Now + 0.45;
        ResolveShopContext();
        bAlertActive = (Now >= RecoverUntil) && EvaluateDefenseAlert(Hostiles, bWallBreached);
        if (bAlertActive)
        {
            LastThreatSeenAt = Now;
            if (DefenseState == EElfMageDefenseState::AtDesk || DefenseState == EElfMageDefenseState::ReturningToDesk)
            {
                const float BestS = ChooseBestBalconyS(Hostiles, false);
                StartMoveToBalconyS(BestS, EElfMageDefenseState::MovingToBalcony);
                UE_LOG(LogTemp, Display, TEXT("ELFMAGE_DEFENSE Alert triggered (wallBreached=%d hostiles=%d) -> moving to balcony S=%.0f cm"),
                    bWallBreached ? 1 : 0, Hostiles.Num(), BestS);
            }
        }
    }

    switch (DefenseState)
    {
    case EElfMageDefenseState::AtDesk:
        break;

    case EElfMageDefenseState::MovingToBalcony:
    {
        if (StepMovement(DeltaSeconds, ElfMageProfile::JogSpeedCM))
        {
            NextGlobalCastAt = FMath::Max(NextGlobalCastAt, Now + ElfMageProfile::BalconyArriveCastDelay);
            SetDefenseState(EElfMageDefenseState::BalconyWatch);
        }
        break;
    }

    case EElfMageDefenseState::Repositioning:
    {
        // Dynamic mid-stride tracking along the continuous 12.16 m L-Balcony:
        // smoothly adjust GoalBalconyS if threats move around the corner, or break early to fire if a great shot opens!
        if (bOnBalcony && Now >= NextCombatDecisionAt)
        {
            NextCombatDecisionAt = Now + 0.35;
            if (EvaluateDefenseAlert(Hostiles, bWallBreached) && Now >= RecoverUntil)
            {
                LastThreatSeenAt = Now;
                int32 Cl = 0; FVector Cc = FVector::ZeroVector;
                AActor* LiveTgt = SelectPrimaryTarget(Hostiles, Cl, Cc);
                if (IsValid(LiveTgt)) CurrentTarget = LiveTgt;

                const float UpdatedS = ChooseBestBalconyS(Hostiles, false);
                if (FMath::Abs(UpdatedS - GoalBalconyS) >= 130.f)
                {
                    GoalBalconyS = UpdatedS;
                }
            }
        }

        const float RemS = FMath::Abs(GoalBalconyS - CurrentBalconyS);
        const float MoveSpd = (RemS > 320.f) ? ElfMageProfile::BalconyStrideSpeedCM : ElfMageProfile::WalkSpeedCM;
        if (StepMovement(DeltaSeconds, MoveSpd))
        {
            NextPatrolShiftAt = Now + FMath::FRandRange(3.2f, 5.2f);
            SetDefenseState(EElfMageDefenseState::BalconyWatch);
        }
        break;
    }

    case EElfMageDefenseState::BalconyWatch:
    {
        if (AActor* Tgt = CurrentTarget.Get(); IsValid(Tgt))
        {
            TurnSmoothlyToward(Tgt->GetActorLocation(), DeltaSeconds, 420.f);
            RepAimPitchDeg = FMath::FInterpTo(RepAimPitchDeg, ComputeAimPitchToward(Tgt->GetActorLocation()), DeltaSeconds, 7.f);
        }
        else if (bOnBalcony)
        {
            // Look gracefully outward over the balustrade while scanning the street!
            const FVector OutLook = GetActorLocation() + BalconyOutwardNormalAtS(CurrentBalconyS) * 400.f;
            TurnSmoothlyToward(OutLook, DeltaSeconds, 240.f);
            RepAimPitchDeg = FMath::FInterpTo(RepAimPitchDeg, -8.f, DeltaSeconds, 4.f);
        }

        if (Now >= NextCombatDecisionAt)
        {
            NextCombatDecisionAt = Now + 0.25;
            if (EvaluateDefenseAlert(Hostiles, bWallBreached) && Now >= RecoverUntil)
            {
                LastThreatSeenAt = Now;
                if (!TryChooseAndBeginSpell(Hostiles, Now))
                {
                    // No spell fired right now (either on cooldown, adjusting angle, or hostiles approaching out of range):
                    // freely glide along the 12.16 m L-Balcony to find a fresher/cleaner firing angle or patrol the rail!
                    const bool bHasVisible = CurrentTarget.IsValid();
                    const bool bShouldShift = !bHasVisible || (CastsSinceReposition >= 1 && StateTimer >= 0.35) || (StateTimer >= 1.25);
                    if (bShouldShift)
                    {
                        float TargetS = ChooseBestBalconyS(Hostiles, CastsSinceReposition >= 1);
                        if (!bHasVisible && FMath::Abs(TargetS - CurrentBalconyS) < 95.f && Now >= NextPatrolShiftAt)
                        {
                            // Wall breached & threats approaching out of range -> active living patrol along balcony wing!
                            static const float PatrolMarks[] = { 90.f, 298.f, 540.f, 764.f, 990.f, 1140.f };
                            float BestPatrol = TargetS;
                            float BestSpan = 0.f;
                            for (const float M : PatrolMarks)
                            {
                                const float Span = FMath::Abs(M - CurrentBalconyS);
                                if (Span >= 180.f && Span <= 460.f && Span > BestSpan)
                                {
                                    BestSpan = Span;
                                    BestPatrol = M;
                                }
                            }
                            TargetS = BestPatrol;
                            NextPatrolShiftAt = Now + FMath::FRandRange(3.6f, 5.5f);
                        }
                        if (FMath::Abs(TargetS - CurrentBalconyS) >= 85.f)
                        {
                            StartMoveToBalconyS(TargetS, EElfMageDefenseState::Repositioning);
                        }
                    }
                    if (!CurrentTarget.IsValid() && !Hostiles.IsEmpty())
                    {
                        CurrentTarget = Hostiles[0];
                    }
                }
            }
            else if (Now - LastThreatSeenAt >= ElfMageProfile::PostClearWatchSeconds)
            {
                CurrentTarget.Reset();
                StartReturnToDesk();
                UE_LOG(LogTemp, Display, TEXT("ELFMAGE_DEFENSE Threats cleared -> returning to 2F Executive Desk"));
            }
        }
        break;
    }

    case EElfMageDefenseState::CastGatherFast:
    case EElfMageDefenseState::CastGatherHeavy:
    {
        if (AActor* Tgt = PendingTargetActor.Get(); IsValid(Tgt))
        {
            TurnSmoothlyToward(Tgt->GetActorLocation(), DeltaSeconds, 500.f);
            RepAimPitchDeg = FMath::FInterpTo(RepAimPitchDeg, ComputeAimPitchToward(Tgt->GetActorLocation()), DeltaSeconds, 10.f);
        }
        if (StateTimer >= PendingGatherDuration)
        {
            if (PendingSpell == EElfMageFireSpell::DragonBreath)
            {
                AActor* Target = PendingTargetActor.Get();
                PendingSpell = EElfMageFireSpell::None;
                if (IsValid(Target))
                {
                    BeginDragonBreathChannel(Target, Now);
                }
                else
                {
                    SetDefenseState(EElfMageDefenseState::BalconyWatch);
                }
            }
            else
            {
                const EElfMageDefenseState RelState = (DefenseState == EElfMageDefenseState::CastGatherHeavy)
                    ? EElfMageDefenseState::CastReleaseHeavy
                    : EElfMageDefenseState::CastReleaseFast;
                bPendingSpellReleased = false;
                SetDefenseState(RelState, PendingSpell, PendingReleaseDuration);
            }
        }
        break;
    }

    case EElfMageDefenseState::CastReleaseFast:
    case EElfMageDefenseState::CastReleaseHeavy:
    {
        if (AActor* Tgt = PendingTargetActor.Get(); IsValid(Tgt))
        {
            TurnSmoothlyToward(Tgt->GetActorLocation(), DeltaSeconds, 360.f);
            RepAimPitchDeg = FMath::FInterpTo(RepAimPitchDeg, ComputeAimPitchToward(Tgt->GetActorLocation()), DeltaSeconds, 10.f);
        }
        // Synchronize spell launch with the exact Contact frame of the staff forward thrust!
        if (!bPendingSpellReleased && StateTimer >= PendingContactDelay)
        {
            bPendingSpellReleased = true;
            ReleasePendingSpell(Now);
        }
        if (StateTimer >= PendingReleaseDuration)
        {
            SetDefenseState(EElfMageDefenseState::BalconyWatch);
        }
        break;
    }

    case EElfMageDefenseState::ReturningToDesk:
    {
        if (StepMovement(DeltaSeconds, ElfMageProfile::WalkSpeedCM))
        {
            // Snap cleanly back to her exact R7/R8 Executive Desk facing (+100 deg shop-local)
            if (const AActor* Site = MagicShopSite.Get())
            {
                const FTransform DeskTf = GetStandingTransform(*Site);
                SetActorLocationAndRotation(DeskTf.GetLocation(), DeskTf.GetRotation().Rotator(), false, nullptr, ETeleportType::None);
            }
            bOnBalcony = false;
            OfficeNodeIndex = ElfMageBalconyNav::Desk;
            RepAimPitchDeg = 0.f;
            SetBalconyDoorOpen(false);
            if (bFlameArmorActive)
            {
                bFlameArmorActive = false;
                ForceNetUpdate();
            }
            SetDefenseState(EElfMageDefenseState::AtDesk);
        }
        break;
    }

    default:
        break;
    }
}

bool AVillageElfMage::TryChooseAndBeginSpell(const TArray<AActor*>& Hostiles, double Now)
{
    int32 ClusterCount = 0;
    FVector ClusterCenter = FVector::ZeroVector;
    AActor* Primary = SelectPrimaryTarget(Hostiles, ClusterCount, ClusterCenter);
    CurrentTarget = Primary;

    // Enforce rhythmic inter-cast breathing/repositioning interval so the Archmage never chains spells back-to-back!
    if (Now < NextGlobalCastAt)
    {
        return false;
    }

    // 1. Flame Armor (Self-Buff) — heroic sky-call staff raise to ignite burning shield
    if (!bFlameArmorActive && Now >= NextFlameArmorAt)
    {
        PendingSpell = EElfMageFireSpell::FlameArmor;
        PendingTargetActor = Primary;
        PendingGatherDuration = 0.44f;
        PendingReleaseDuration = 0.72f;
        PendingContactDelay = 0.21f;
        bPendingSpellReleased = false;
        SetDefenseState(EElfMageDefenseState::CastGatherHeavy, EElfMageFireSpell::FlameArmor, PendingGatherDuration);
        return true;
    }

    if (!IsValid(Primary)) return false;

    const FVector Eye = GetPawnViewLocation();
    const float DistToPrimary = FVector::Distance(Eye, Primary->GetActorLocation());
    FMonsterCoreStats TargetStats;
    const bool bHeavyOrElite = MonsterCoreStats::Get(Primary, TargetStats)
        && (TargetStats.Rank >= EMonsterRank::Elite || TargetStats.ToughnessClass == EMonsterToughnessClass::Heavy || TargetStats.ToughnessClass == EMonsterToughnessClass::Colossal);
    const bool bHeavyWindowReady = (Now >= NextHeavySpellAt);

    // 2. Dragon Breath (Lv.6) — close-range flame torrent when monsters push under/near the balcony (<= 14 m)!
    if (bHeavyWindowReady && DistToPrimary <= ElfMageProfile::SpellRangeDragonBreathCM && Now >= NextDragonBreathAt)
    {
        PendingSpell = EElfMageFireSpell::DragonBreath;
        PendingTargetActor = Primary;
        PendingTargetPoint = Primary->GetActorLocation();
        PendingGatherDuration = 0.48f;
        PendingReleaseDuration = 0.45f;
        PendingContactDelay = 0.16f;
        bPendingSpellReleased = false;
        SetDefenseState(EElfMageDefenseState::CastGatherFast, EElfMageFireSpell::DragonBreath, PendingGatherDuration);
        return true;
    }

    // 3. Meteor Strike (Lv.6) — rare signature Sky-Call AoE breaker on real packs (>= 3 enemies) or Heavy/Elite within 32 m!
    if (bHeavyWindowReady && (ClusterCount >= 3 || bHeavyOrElite) && DistToPrimary <= ElfMageProfile::SpellRangeMeteorCM && Now >= NextMeteorAt)
    {
        FVector GroundPt, GroundN;
        if (FindGroundBelow(ClusterCount >= 3 ? ClusterCenter : Primary->GetActorLocation(), GroundPt, GroundN))
        {
            PendingSpell = EElfMageFireSpell::Meteor;
            PendingTargetActor = Primary;
            PendingTargetPoint = GroundPt;
            PendingTargetNormal = GroundN;
            PendingGatherDuration = 0.62f;
            PendingReleaseDuration = 0.88f;
            PendingContactDelay = 0.24f;
            bPendingSpellReleased = false;
            SetDefenseState(EElfMageDefenseState::CastGatherHeavy, EElfMageFireSpell::Meteor, PendingGatherDuration);
            return true;
        }
    }

    // 4. Fire Tornado (Lv.6) — sweeping area-denial vortex corridor on clusters or close pushes within 26 m!
    if (bHeavyWindowReady && (ClusterCount >= 2 || DistToPrimary <= 2000.f) && DistToPrimary <= ElfMageProfile::SpellRangeFireTornadoCM
        && Now >= NextFireTornadoAt && (GetNetMode() == NM_DedicatedServer || AFPSFireTornado::HasBasicAssets(FireTornadoAssets)))
    {
        FVector GroundPt, GroundN;
        if (FindGroundBelow(Primary->GetActorLocation(), GroundPt, GroundN))
        {
            PendingSpell = EElfMageFireSpell::FireTornado;
            PendingTargetActor = Primary;
            PendingTargetPoint = GroundPt;
            PendingTargetNormal = GroundN;
            PendingGatherDuration = 0.56f;
            PendingReleaseDuration = 0.84f;
            PendingContactDelay = 0.23f;
            bPendingSpellReleased = false;
            SetDefenseState(EElfMageDefenseState::CastGatherHeavy, EElfMageFireSpell::FireTornado, PendingGatherDuration);
            return true;
        }
    }

    // 5. Fireball (Lv.6) — measured player-synced primary balcony fire support within 34 m!
    if (DistToPrimary <= ElfMageProfile::SpellRangeFireballCM && Now >= NextFireballAt)
    {
        PendingSpell = EElfMageFireSpell::Fireball;
        PendingTargetActor = Primary;
        PendingTargetPoint = Primary->GetActorLocation() + FVector(0., 0., 28.);
        PendingGatherDuration = 0.44f;
        PendingReleaseDuration = 0.72f;
        PendingContactDelay = 0.19f;
        bPendingSpellReleased = false;
        SetDefenseState(EElfMageDefenseState::CastGatherFast, EElfMageFireSpell::Fireball, PendingGatherDuration);
        return true;
    }

    return false;
}

void AVillageElfMage::ReleasePendingSpell(double Now)
{
    AActor* Target = PendingTargetActor.Get();
    const EElfMageFireSpell Spell = PendingSpell;
    PendingSpell = EElfMageFireSpell::None;
    const float AnimTail = FMath::Max(0.f, PendingReleaseDuration - PendingContactDelay);

    if (bOnBalcony)
    {
        LastCastBalconyS = CurrentBalconyS;
        ++CastsSinceReposition;
    }

    if (Spell == EElfMageFireSpell::FlameArmor)
    {
        ActivateFlameArmor(Now);
        NextGlobalCastAt = Now + AnimTail + FMath::FRandRange(ElfMageProfile::GlobalCastGapBuffMin, ElfMageProfile::GlobalCastGapBuffMax);
        return;
    }

    if (Spell == EElfMageFireSpell::Meteor)
    {
        FVector GroundPt = PendingTargetPoint;
        FVector GroundN = PendingTargetNormal;
        if (IsValid(Target))
        {
            FindGroundBelow(Target->GetActorLocation(), GroundPt, GroundN);
        }
        if (ExecuteMeteor(Target, GroundPt, GroundN))
        {
            NextMeteorAt = Now + ElfMageProfile::CooldownMeteor;
            NextHeavySpellAt = Now + ElfMageProfile::HeavySpellShareGap;
            NextGlobalCastAt = Now + AnimTail + FMath::FRandRange(ElfMageProfile::GlobalCastGapHeavyMin, ElfMageProfile::GlobalCastGapHeavyMax);
        }
        return;
    }

    if (Spell == EElfMageFireSpell::FireTornado)
    {
        FVector GroundPt = PendingTargetPoint;
        FVector GroundN = PendingTargetNormal;
        if (IsValid(Target))
        {
            FindGroundBelow(Target->GetActorLocation(), GroundPt, GroundN);
        }
        if (ExecuteFireTornado(Target, GroundPt))
        {
            NextFireTornadoAt = Now + ElfMageProfile::CooldownFireTornado;
            NextHeavySpellAt = Now + ElfMageProfile::HeavySpellShareGap;
            NextGlobalCastAt = Now + AnimTail + FMath::FRandRange(ElfMageProfile::GlobalCastGapHeavyMin, ElfMageProfile::GlobalCastGapHeavyMax);
        }
        return;
    }

    if (Spell == EElfMageFireSpell::Fireball)
    {
        FVector Aim = PendingTargetPoint;
        if (IsValid(Target))
        {
            Aim = Target->GetActorLocation() + FVector(0., 0., 28.);
            if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>())
            {
                Aim = Cap->GetComponentLocation() + FVector(0., 0., Cap->GetScaledCapsuleHalfHeight() * 0.2f);
            }
        }
        ExecuteFireball(Target, Aim);
        NextFireballAt = Now + ElfMageProfile::CooldownFireball;
        NextGlobalCastAt = Now + AnimTail + FMath::FRandRange(ElfMageProfile::GlobalCastGapFastMin, ElfMageProfile::GlobalCastGapFastMax);
        return;
    }
}

// ============================================================================
// 5 FIRE SPELL SNAPSHOT BUILDERS (ALLY FIRE-SUPPORT BALANCED)
// ============================================================================

FFireballCast AVillageElfMage::BuildFireballSnapshot() const
{
    const auto Derived = CoreCombatFormula::Player(ElfMageProfile::BaseAttributes, ElfMageProfile::ArchmageLevel);
    const int32 L = ElfMageProfile::FireballLevel;
    const float MAtk = static_cast<float>(Derived.Matk);
    const float BurnMAtk = MAtk * ElfMageProfile::AllyBurnMagicScale;
    const float StaffMul = 1.f + ElfMageProfile::StaffFireDamageBonus + ElfMageProfile::StaffMagicDamageBonus;

    FFireballCast C;
    C.MagicMultiplier = 8.5f + (L - 1) * 0.5f;
    C.Damage = FMath::FloorToFloat(MAtk * C.MagicMultiplier * StaffMul * ElfMageProfile::AllySpellDamageScale);
    C.Radius = (80.f + L * 5.f) * 1.5f * 1.65f * ElfMageProfile::StaffFireballRadiusScale;
    C.Speed = 2400.f;
    C.Range = ElfMageProfile::SpellRangeFireballCM;
    C.Gravity = 340.f;
    C.DropDelay = 0.55f;
    C.Cooldown = ElfMageProfile::CooldownFireball;
    C.HoverDuration = 8.f;
    C.CriticalChance = static_cast<float>(Derived.Crit) + ElfMageProfile::StaffMagicCritBonus;
    C.CriticalDamageBonus = 0.40f;
    C.MagicPenetration = ElfMageProfile::StaffMagicPenetration;
    C.BurnMagicAttack = BurnMAtk;
    C.BurnMultiplier = ElfMageProfile::StaffPendantBurnMul;
    C.BurnSeconds = ElfMageProfile::StaffPendantBurnSec;
    C.BurnTick = 0.5f;
    C.SpecBurnStacks = 1;
    C.SpecBurnMagicAttack = BurnMAtk;
    C.SpecBurnSeconds = 3.0f;
    C.SpecBurnMultiplier = 0.30f;
    return C;
}

FFireTornadoCast AVillageElfMage::BuildFireTornadoSnapshot() const
{
    const auto Derived = CoreCombatFormula::Player(ElfMageProfile::BaseAttributes, ElfMageProfile::ArchmageLevel);
    const int32 L = ElfMageProfile::FireTornadoLevel;
    const int32 K = L - 1;
    const float Growth = static_cast<float>(K) / 19.f;
    const float MAtk = static_cast<float>(Derived.Matk);
    const float BurnMAtk = MAtk * ElfMageProfile::AllyBurnMagicScale;
    const float StaffMul = 1.f + ElfMageProfile::StaffFireDamageBonus + ElfMageProfile::StaffMagicDamageBonus;

    FFireTornadoCast C;
    C.MagicAttack = BurnMAtk;
    C.Damage = FMath::FloorToFloat((18.f + K * 2.5f + MAtk * (3.2f + K * 0.16f)) * StaffMul * ElfMageProfile::AllySpellDamageScale);
    C.Radius = FMath::Lerp(155.f, 280.f, Growth);
    C.Height = FMath::Lerp(400.f, 700.f, Growth);
    C.Distance = FMath::Lerp(1100.f, 2000.f, Growth);
    C.MoveSpeed = 360.f;
    C.Duration = C.Distance / C.MoveSpeed;
    C.TickSeconds = 0.55f;
    C.Cooldown = ElfMageProfile::CooldownFireTornado;
    C.CriticalChance = static_cast<float>(Derived.Crit) + ElfMageProfile::StaffMagicCritBonus;
    C.CriticalDamageBonus = 0.40f;
    C.MagicPenetration = ElfMageProfile::StaffMagicPenetration;
    C.BurnStacks = 1;
    C.BurnSeconds = 2.5f;
    C.BurnMultiplier = 0.25f;
    C.SlowPercent = 0.20f;
    C.SlowSeconds = 1.0f;
    C.PullStrengthCM = 120.f;
    C.EndBlastDamage = FMath::FloorToFloat(C.Damage * 1.25f);
    C.EndBlastRadius = C.Radius * 1.25f;
    C.EndBlastStunSeconds = 0.4f;
    C.EndBlastToughness = 110.f;
    C.PendantBurnMultiplier = ElfMageProfile::StaffPendantBurnMul;
    C.PendantBurnSeconds = ElfMageProfile::StaffPendantBurnSec;
    C.PendantBurnTick = 0.5f;
    return C;
}

FFireMagicCast AVillageElfMage::BuildMeteorSnapshot() const
{
    const auto Derived = CoreCombatFormula::Player(ElfMageProfile::BaseAttributes, ElfMageProfile::ArchmageLevel);
    const int32 L = ElfMageProfile::MeteorLevel;
    const int32 K = L - 1;
    const float Growth = static_cast<float>(K) / 19.f;
    const float MAtk = static_cast<float>(Derived.Matk);
    const float BurnMAtk = MAtk * ElfMageProfile::AllyBurnMagicScale;
    const float StaffMul = 1.f + ElfMageProfile::StaffFireDamageBonus + ElfMageProfile::StaffMagicDamageBonus;

    FFireMagicCast C;
    C.Skill = TEXT("meteor");
    C.MagicAttack = BurnMAtk;
    C.Damage = FMath::FloorToFloat((80.f + K * 10.f + MAtk * (20.f + K * 1.2f)) * StaffMul * ElfMageProfile::AllySpellDamageScale);
    C.AuraDamage = FMath::FloorToFloat((10.f + K * 1.f + MAtk * (1.3f + K * 0.09f)) * StaffMul * ElfMageProfile::AllySpellDamageScale);
    C.Radius = FMath::Min(460.f, 380.f + L * 10.f); // Bounded 4.4 m courtyard impact
    C.AuraRadius = FMath::Min(380.f, 320.f + L * 10.f);
    C.Duration = 2.5f + FMath::FloorToFloat(Growth * 2.f) + 1.0f;
    C.Range = ElfMageProfile::SpellRangeMeteorCM;
    C.FallSeconds = 0.65f;
    C.TickSeconds = 0.6f;
    C.StunSeconds = 1.2f;
    C.BurnStacks = 1;
    C.BurnSeconds = 3.0f;
    C.BurnMultiplier = 0.35f;
    C.AuraBurnStacks = 0;
    C.AuraBurnSeconds = 0.f;
    C.AuraBurnMultiplier = 0.f;
    C.AuraSlowPercent = 0.22f;
    C.AuraSlowSeconds = 1.0f;
    C.ImpactEdgeMinRatio = 0.55f;
    C.ImpactToughness = 160.f;
    C.FireVulnBonus = 0.f;
    C.FireVulnSeconds = 0.f;
    C.bStarfallCore = false; // Reserve Starfall triple-meteor core exclusively for the player's endgame mastery!
    C.StarfallCount = 0;
    C.CriticalChance = static_cast<float>(Derived.Crit) + ElfMageProfile::StaffMagicCritBonus;
    C.CriticalDamageBonus = 0.40f;
    C.MagicPenetration = ElfMageProfile::StaffMagicPenetration;
    C.PendantBurnMultiplier = ElfMageProfile::StaffPendantBurnMul;
    C.PendantBurnSeconds = ElfMageProfile::StaffPendantBurnSec;
    C.PendantBurnTick = 0.5f;
    return C;
}

FFireMagicCast AVillageElfMage::BuildDragonBreathSnapshot() const
{
    const auto Derived = CoreCombatFormula::Player(ElfMageProfile::BaseAttributes, ElfMageProfile::ArchmageLevel);
    const int32 L = ElfMageProfile::DragonBreathLevel;
    const int32 K = L - 1;
    const float MAtk = static_cast<float>(Derived.Matk);
    const float BurnMAtk = MAtk * ElfMageProfile::AllyBurnMagicScale;
    const float StaffMul = 1.f + ElfMageProfile::StaffFireDamageBonus + ElfMageProfile::StaffMagicDamageBonus;

    FFireMagicCast C;
    C.Skill = TEXT("dragonBreath");
    C.MagicAttack = BurnMAtk;
    C.Damage = FMath::FloorToFloat((25.f + K * 3.f + MAtk * (3.4f + K * 0.24f)) * StaffMul * 0.28f);
    C.Radius = ElfMageProfile::SpellRangeDragonBreathCM;
    C.ArcDegrees = 68.f;
    C.Duration = ElfMageProfile::DragonBreathDuration;
    C.Range = ElfMageProfile::SpellRangeDragonBreathCM;
    C.TickSeconds = 0.45f;
    C.BurnStacks = 1;
    C.BurnSeconds = 2.0f;
    C.BurnMultiplier = 0.25f;
    C.DragonRampPerStack = 0.04f;
    C.DragonRampMaxStacks = 4;
    C.DragonTickToughness = 45.f;
    C.DragonSlowPercent = 0.22f;
    C.DragonSlowSeconds = 1.0f;
    C.DragonPushRangeCM = 750.f;
    C.DragonPushCM = 90.f;
    C.CriticalChance = static_cast<float>(Derived.Crit) + ElfMageProfile::StaffMagicCritBonus;
    C.CriticalDamageBonus = 0.40f;
    C.MagicPenetration = ElfMageProfile::StaffMagicPenetration;
    C.PendantBurnMultiplier = ElfMageProfile::StaffPendantBurnMul;
    C.PendantBurnSeconds = ElfMageProfile::StaffPendantBurnSec;
    C.PendantBurnTick = 0.5f;
    return C;
}

FFireMagicCast AVillageElfMage::BuildFlameArmorSnapshot() const
{
    const auto Derived = CoreCombatFormula::Player(ElfMageProfile::BaseAttributes, ElfMageProfile::ArchmageLevel);
    const int32 L = ElfMageProfile::FlameArmorLevel;
    const float MAtk = static_cast<float>(Derived.Matk);
    const float BurnMAtk = MAtk * ElfMageProfile::AllyBurnMagicScale;
    const float IntAttr = static_cast<float>(ElfMageProfile::BaseAttributes.Int);
    const float StaffMul = 1.f + ElfMageProfile::StaffFireDamageBonus + ElfMageProfile::StaffMagicDamageBonus;

    FFireMagicCast C;
    C.Skill = TEXT("flameArmor");
    C.MagicAttack = BurnMAtk;
    C.Damage = FMath::FloorToFloat((10.f + L * 2.5f + MAtk * (0.35f + L * 0.06f) + IntAttr * (0.35f + L * 0.06f)) * StaffMul * ElfMageProfile::AllySpellDamageScale);
    C.AuraDamage = FMath::FloorToFloat((5.f + L * 2.f + MAtk * (0.12f + L * 0.03f) + IntAttr * (0.12f + L * 0.03f)) * StaffMul * ElfMageProfile::AllySpellDamageScale);
    C.AuraRadius = (130.f + L * 6.f) * 1.4f;
    C.Duration = ElfMageProfile::FlameArmorDuration;
    C.TickSeconds = 0.6f;
    C.CriticalChance = static_cast<float>(Derived.Crit) + ElfMageProfile::StaffMagicCritBonus;
    C.CriticalDamageBonus = 0.40f;
    C.MagicPenetration = ElfMageProfile::StaffMagicPenetration;
    C.PendantBurnMultiplier = ElfMageProfile::StaffPendantBurnMul;
    C.PendantBurnSeconds = ElfMageProfile::StaffPendantBurnSec;
    C.PendantBurnTick = 0.5f;
    return C;
}

// ============================================================================
// 5 FIRE SPELL EXECUTORS & REPLICATED VISUALS
// ============================================================================

void AVillageElfMage::MulticastPlaySpellCastSfx_Implementation(FVector_NetQuantize Origin, float Volume, float Pitch)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (!bDefenseAssetsReady && !DefenseAssetHandle.IsValid()) RequestDefenseAssets();
    if (!FireCastSound)
    {
        static const TCHAR* CastSfxPath = TEXT("/Game/Skills/FireMagic20260921/S_FireMagicCast.S_FireMagicCast");
        FireCastSound = Cast<USoundBase>(FSoftObjectPath(CastSfxPath).ResolveObject());
        if (!FireCastSound) FireCastSound = LoadObject<USoundBase>(nullptr, CastSfxPath);
    }
    if (FireCastSound)
    {
        ColdSteelSpatialAudio::PlayAtLocation(this, FireCastSound, Origin, EColdSteelAudioTier::BowAndMelee, Volume, Pitch);
    }
}

void AVillageElfMage::MulticastSpawnArmorSpark_Implementation(FVector_NetQuantize Location)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (!bDefenseAssetsReady && !DefenseAssetHandle.IsValid()) RequestDefenseAssets();
    if (!FireSparksFX)
    {
        static const TCHAR* SparksPath = TEXT("/Game/Skills/FireMagic20260921/NS_FireMagicSparks.NS_FireMagicSparks");
        FireSparksFX = Cast<UNiagaraSystem>(FSoftObjectPath(SparksPath).ResolveObject());
        if (!FireSparksFX) FireSparksFX = LoadObject<UNiagaraSystem>(nullptr, SparksPath);
    }
    if (FireSparksFX)
    {
        UNiagaraFunctionLibrary::SpawnSystemAtLocation(this, FireSparksFX, Location,
            FRotator::ZeroRotator, FVector(1.f), true, true, ENCPoolMethod::AutoRelease);
    }
}

void AVillageElfMage::ExecuteFireball(AActor* Target, const FVector& AimPoint)
{
    UWorld* World = GetWorld();
    if (!World || !HasAuthority()) return;

    const FFireballCast Snap = BuildFireballSnapshot();
    const FVector LaunchOrigin = GetStaffCrystalTipWorld() + GetActorForwardVector() * 24.f;
    const FRotator LaunchRot = (AimPoint - LaunchOrigin).GetSafeNormal().Rotation();

    FActorSpawnParameters Params;
    Params.Owner = this;
    Params.Instigator = this;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

    if (auto* Orb = World->SpawnActor<AFPSFireballProjectile>(LaunchOrigin, LaunchRot, Params))
    {
        Orb->PrepareAutonomous(this, Snap, LaunchOrigin, FireballCoreFX, FireballTrailFX, FireballImpactFX, FireballWaveMat, FireballImpactSound);
        Orb->LaunchAt(AimPoint, Cast<APawn>(Target));
    }
    MulticastPlaySpellCastSfx(LaunchOrigin, 0.80f, FMath::FRandRange(0.96f, 1.06f));
}

bool AVillageElfMage::ExecuteFireTornado(AActor* Target, const FVector& TargetPoint)
{
    UWorld* World = GetWorld();
    if (!World || !HasAuthority() || (GetNetMode() != NM_DedicatedServer && !AFPSFireTornado::HasBasicAssets(FireTornadoAssets))) return false;

    const FFireTornadoCast Snap = BuildFireTornadoSnapshot();
    // Spawn on walkable ground slightly in front of the target along the balcony->target vector so the vortex sweeps straight through the cluster!
    FVector Dir2D = (TargetPoint - GetActorLocation()).GetSafeNormal2D();
    if (Dir2D.IsNearlyZero()) Dir2D = GetActorForwardVector().GetSafeNormal2D();

    FVector SpawnOrigin = TargetPoint;
    FVector BackProbe = TargetPoint - Dir2D * FMath::Min(380.f, FVector::Dist2D(GetActorLocation(), TargetPoint) * 0.35f);
    FVector GroundPt, GroundN;
    if (FindGroundBelow(BackProbe, GroundPt, GroundN))
    {
        SpawnOrigin = GroundPt;
    }

    FActorSpawnParameters Params;
    Params.Owner = this;
    Params.Instigator = this;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

    auto* Vortex = World->SpawnActor<AFPSFireTornado>(SpawnOrigin, Dir2D.Rotation(), Params);
    if (!Vortex || !Vortex->InitializeTornado(this, Snap, SpawnOrigin, Dir2D, FireTornadoAssets))
    {
        if (Vortex) Vortex->Destroy();
        return false;
    }
    Vortex->ActivateTornado();
    MulticastPlaySpellCastSfx(GetStaffCrystalTipWorld(), 0.90f, 0.88f);
    return true;
}

bool AVillageElfMage::ExecuteMeteor(AActor* /*Target*/, const FVector& GroundPoint, const FVector& Normal)
{
    UWorld* World = GetWorld();
    if (!World || !HasAuthority()) return false;

    const FFireMagicCast Snap = BuildMeteorSnapshot();
    FActorSpawnParameters Params;
    Params.Owner = this;
    Params.Instigator = this;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

    auto* Strike = World->SpawnActor<AFPSMeteorStrike>(GroundPoint, FRotator::ZeroRotator, Params);
    if (!Strike || !Strike->InitializeStrike(this, Snap, GroundPoint, Normal))
    {
        if (Strike) Strike->Destroy();
        return false;
    }
    MulticastPlaySpellCastSfx(GetStaffCrystalTipWorld(), 0.95f, 0.82f);
    return true;
}

void AVillageElfMage::ActivateFlameArmor(double Now)
{
    bFlameArmorActive = true;
    FlameArmorExpiresAt = Now + ElfMageProfile::FlameArmorDuration;
    NextFlameArmorAt = Now + ElfMageProfile::CooldownFlameArmor;
    FlameArmorAuraClock = 0.f;
    UpdateTickAndNetCadence();
    ForceNetUpdate();
    MulticastPlaySpellCastSfx(GetActorLocation(), 0.82f, 1.08f);
    SyncFlameArmorVisuals(0.f);
}

void AVillageElfMage::TickAuthorityFlameArmor(float DeltaSeconds, double Now)
{
    if (!bFlameArmorActive) return;
    if (Now >= FlameArmorExpiresAt)
    {
        bFlameArmorActive = false;
        UpdateTickAndNetCadence();
        ForceNetUpdate();
        return;
    }
    FlameArmorAuraClock += DeltaSeconds;
    const FFireMagicCast Snap = BuildFlameArmorSnapshot();
    if (FlameArmorAuraClock >= Snap.TickSeconds)
    {
        FlameArmorAuraClock -= Snap.TickSeconds;
        auto* Model = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
        if (!Model) return;
        const FVector Feet = GetActorLocation() - FVector(0., 0., CapsuleHalfHeight - 5.);
        FFireMagicRewards DummyRewards;
        for (AActor* Target : FireMagic::GroundTargets(this, Feet, FVector::UpVector, Snap.AuraRadius))
        {
            if (Model->ApplyFireMagicHit(this, Target, Snap, Snap.AuraDamage, DummyRewards))
            {
                MulticastSpawnArmorSpark(Target->GetActorLocation());
            }
        }
    }
}

void AVillageElfMage::BeginDragonBreathChannel(AActor* Target, double Now)
{
    if (!IsValid(Target)) return;
    PendingTargetActor = Target;
    CurrentTarget = Target;
    DragonExpiresAt = Now + ElfMageProfile::DragonBreathDuration;
    NextDragonBreathAt = Now + ElfMageProfile::CooldownDragonBreath;
    NextHeavySpellAt = Now + ElfMageProfile::DragonBreathDuration + ElfMageProfile::HeavySpellShareGap;
    DragonDamageClock = 0.f;
    DragonTargetHitCounts.Reset();

    const FVector Tip = GetStaffCrystalTipWorld();
    const FVector TargetPt = Target->GetActorLocation() + FVector(0., 0., 24.);
    DragonAimRotation = (TargetPt - Tip).GetSafeNormal().Rotation();
    RepAimPitchDeg = FMath::Clamp(DragonAimRotation.Pitch, -42.f, 24.f);
    SetActorRotation(FRotator(0.f, DragonAimRotation.Yaw, 0.f));

    if (bOnBalcony)
    {
        LastCastBalconyS = CurrentBalconyS;
        ++CastsSinceReposition;
    }

    bDragonBreathActive = true;
    SetDefenseState(EElfMageDefenseState::ChannelDragonBreath, EElfMageFireSpell::DragonBreath, ElfMageProfile::DragonBreathDuration);
    ForceNetUpdate();
    SyncDragonBreathVisuals(0.f);
}

void AVillageElfMage::TickAuthorityDragonBreath(float DeltaSeconds, double Now)
{
    if (!bDragonBreathActive || Now >= DragonExpiresAt)
    {
        EndDragonBreathChannel();
        return;
    }

    // Track primary target smoothly (or switch to closest close-range hostile if primary died!)
    AActor* AimTarget = PendingTargetActor.Get();
    auto IsAliveTarget = [](AActor* A)
    {
        const auto* C = IsValid(A) ? A->FindComponentByClass<UMonsterCombatComponent>() : nullptr;
        return C && !C->IsDead();
    };
    if (!IsAliveTarget(AimTarget))
    {
        TArray<AActor*> Hostiles;
        bool bWallBreached = false;
        EvaluateDefenseAlert(Hostiles, bWallBreached);
        AimTarget = nullptr;
        float BestDist = ElfMageProfile::SpellRangeDragonBreathCM;
        for (AActor* H : Hostiles)
        {
            const float D = FVector::Distance(GetPawnViewLocation(), H->GetActorLocation());
            if (D < BestDist && HasLineOfSightFrom(GetPawnViewLocation(), H))
            {
                BestDist = D;
                AimTarget = H;
            }
        }
        PendingTargetActor = AimTarget;
        if (!AimTarget)
        {
            EndDragonBreathChannel();
            return;
        }
    }

    const FVector Origin = GetStaffCrystalTipWorld();
    const FVector AimPt = AimTarget->GetActorLocation() + FVector(0., 0., 24.);
    const FRotator Desired = (AimPt - Origin).GetSafeNormal().Rotation();
    DragonAimRotation = FMath::RInterpTo(DragonAimRotation, Desired, DeltaSeconds, 7.5f);
    RepAimPitchDeg = FMath::Clamp(DragonAimRotation.Pitch, -42.f, 24.f);
    SetActorRotation(FRotator(0.f, DragonAimRotation.Yaw, 0.f));

    // Apply real cone fire damage + thermal ramp + burn + slow + close pushback (mirrors FPSDragonBreath.cpp!)
    const FFireMagicCast Snap = BuildDragonBreathSnapshot();
    DragonDamageClock += DeltaSeconds;
    if (DragonDamageClock >= Snap.TickSeconds)
    {
        DragonDamageClock -= Snap.TickSeconds;
        auto* Model = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
        UWorld* World = GetWorld();
        if (!Model || !World) return;

        const FQuat RotQ = DragonAimRotation.Quaternion();
        const float Slope = FMath::Tan(FMath::DegreesToRadians(Snap.ArcDegrees * 0.5f));

        FCollisionObjectQueryParams Objects;
        Objects.AddObjectTypesToQuery(ECC_Pawn);
        Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ElfMageDragonCone), false, this);
        TArray<FOverlapResult> Overlaps;
        World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, Objects,
            FCollisionShape::MakeSphere(Snap.Radius + 100.f), Query);

        TSet<AActor*> Seen;
        FFireMagicRewards DummyRewards;
        for (const FOverlapResult& O : Overlaps)
        {
            AActor* Target = O.GetActor();
            if (!IsValid(Target) || Target == this || Seen.Contains(Target)) continue;
            Seen.Add(Target);
            if (Target->ActorHasTag(TEXT("Friendly")) || Target->ActorHasTag(TEXT("Wildlife")) || RangedAttackQuery::IsFriendlyUnit(this, Target)) continue;
            auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
            if (!Combat || Combat->IsDead()) continue;

            const FVector Local = RotQ.UnrotateVector(Target->GetActorLocation() - Origin);
            if (Local.X < 0.f || Local.SizeSquared() > FMath::Square(Snap.Radius + 90.f)) continue;
            if (FMath::Abs(Local.Y) > Local.X * Slope + 65.f || FMath::Abs(Local.Z) > 120.f + Local.X * 0.42f) continue;
            if (!HasLineOfSightFrom(Origin, Target)) continue;

            int32& HitCount = DragonTargetHitCounts.FindOrAdd(Target);
            const float RampMul = 1.f + FMath::Min(HitCount, Snap.DragonRampMaxStacks) * Snap.DragonRampPerStack;
            const float TickDmg = FMath::FloorToFloat(Snap.Damage * RampMul);

            if (Model->ApplyFireMagicHit(this, Target, Snap, TickDmg, DummyRewards, Snap.DragonTickToughness))
            {
                ++HitCount;
                if (!Combat->IsDead())
                {
                    if (auto* Status = UCombatStatusFormula::GetOrAdd(Target))
                    {
                        Status->AddBurn(this, Snap.MagicAttack, Snap.BurnStacks, Snap.BurnSeconds, Snap.BurnMultiplier, 0.5f);
                        Status->AddSlow(Snap.DragonSlowSeconds, Snap.DragonSlowPercent);
                    }
                    if (FVector::Dist2D(Origin, Target->GetActorLocation()) <= Snap.DragonPushRangeCM)
                    {
                        const FVector PushDir = (Target->GetActorLocation() - Origin).GetSafeNormal2D();
                        if (!PushDir.IsNearlyZero())
                        {
                            Combat->ReceiveFormationPull(this, Target->GetActorLocation() + PushDir * (Snap.DragonPushCM + 120.f), Snap.DragonPushCM);
                        }
                    }
                }
            }
        }
    }
}

void AVillageElfMage::EndDragonBreathChannel()
{
    if (bDragonBreathActive)
    {
        bDragonBreathActive = false;
        ForceNetUpdate();
    }
    DragonTargetHitCounts.Reset();
    if (DefenseState == EElfMageDefenseState::ChannelDragonBreath)
    {
        if (UWorld* World = GetWorld())
        {
            const double Now = World->GetTimeSeconds();
            NextGlobalCastAt = FMath::Max(NextGlobalCastAt, Now + FMath::FRandRange(ElfMageProfile::GlobalCastGapHeavyMin, ElfMageProfile::GlobalCastGapHeavyMax));
            NextHeavySpellAt = FMath::Max(NextHeavySpellAt, Now + ElfMageProfile::HeavySpellShareGap);
        }
        SetDefenseState(EElfMageDefenseState::BalconyWatch);
    }
}

void AVillageElfMage::SyncFlameArmorVisuals(float /*DeltaSeconds*/)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (!bFlameArmorActive || bRescueFadingOut)
    {
        if (ActiveArmorBodyFX) { ActiveArmorBodyFX->DestroyComponent(); ActiveArmorBodyFX = nullptr; }
        if (ActiveArmorStaffFX) { ActiveArmorStaffFX->DestroyComponent(); ActiveArmorStaffFX = nullptr; }
        return;
    }

    if (!ActiveArmorBodyFX && FlameArmorBodyFX)
    {
        ActiveArmorBodyFX = UNiagaraFunctionLibrary::SpawnSystemAttached(
            FlameArmorBodyFX, GetRootComponent(), NAME_None, FVector(0., 0., -CapsuleHalfHeight + 5.),
            FRotator::ZeroRotator, EAttachLocation::KeepRelativeOffset, false, true);
        if (ActiveArmorBodyFX)
        {
            ActiveArmorBodyFX->SetCastShadow(false);
            ActiveArmorBodyFX->SetVisibleInRayTracing(false);
            ActiveArmorBodyFX->SetVariableFloat(TEXT("User.Fade"), 1.f);
            UThermalTargetSubsystem::RegisterFire(ActiveArmorBodyFX, FVector(78.f, 78.f, 28.f), FVector(0., 0., 28.));
        }
    }
    if (!ActiveArmorStaffFX && FlameArmorWeaponFX && StaffRoot && StaffRoot->IsVisible())
    {
        ActiveArmorStaffFX = UNiagaraFunctionLibrary::SpawnSystemAttached(
            FlameArmorWeaponFX, StaffRoot, NAME_None, FVector(0., 0., 56.),
            FRotator::ZeroRotator, EAttachLocation::KeepRelativeOffset, false, true);
        if (ActiveArmorStaffFX)
        {
            ActiveArmorStaffFX->SetCastShadow(false);
            ActiveArmorStaffFX->SetVisibleInRayTracing(false);
            ActiveArmorStaffFX->SetVariableFloat(TEXT("User.Fade"), 1.f);
        }
    }
}

void AVillageElfMage::SyncDragonBreathVisuals(float DeltaSeconds)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (!bDragonBreathActive || bRescueFadingOut)
    {
        if (bDragonWasPresented)
        {
            StopDragonBreathVisuals();
        }
        return;
    }

    const FVector Origin = GetStaffCrystalTipWorld();
    const FQuat RotQ = DragonAimRotation.Quaternion();
    const float Radius = ElfMageProfile::SpellRangeDragonBreathCM;
    const float ArcDeg = 68.f;

    if (!bDragonWasPresented)
    {
        bDragonWasPresented = true;
        if (DragonStartSfx)
        {
            ColdSteelSpatialAudio::PlayAtLocation(this, DragonStartSfx, Origin, EColdSteelAudioTier::SkillAndMagic, 0.85f);
        }
        if (DragonLoopSfx && !ActiveDragonLoopAudio)
        {
            ActiveDragonLoopAudio = ColdSteelSpatialAudio::SpawnAttached(
                DragonLoopSfx, GetRootComponent(), EColdSteelAudioTier::SkillAndMagic, 0.85f);
        }
        if (DragonVolumeFX && !ActiveDragonFX)
        {
            ActiveDragonFX = NewObject<UNiagaraComponent>(this, TEXT("ArchmageDragonBreathFX"));
            AddInstanceComponent(ActiveDragonFX);
            ActiveDragonFX->SetAutoActivate(false);
            ActiveDragonFX->SetAutoDestroy(false);
            ActiveDragonFX->SetAsset(DragonVolumeFX);
            ActiveDragonFX->SetCastShadow(false);
            ActiveDragonFX->SetCanEverAffectNavigation(false);
            ActiveDragonFX->RegisterComponent();
            ElfMageBalconyNav::ConfigureDragonFX(ActiveDragonFX, Radius, ArcDeg);
            ActiveDragonFX->SetVariableFloat(TEXT("User.Strength"), 1.0f);
            ActiveDragonFX->SetVariableFloat(TEXT("User.EmissionScale"), 1.0f);
            ActiveDragonFX->Activate(true);
        }
    }

    if (ActiveDragonFX)
    {
        ActiveDragonFX->SetWorldLocationAndRotation(ElfMageBalconyNav::DragonFluidCenter(Origin, RotQ, Radius), RotQ);
        ActiveDragonFX->SetVariablePosition(TEXT("User.Origin"), Origin);
        ActiveDragonFX->SetVariableVec3(TEXT("User.Forward"), RotQ.GetForwardVector());
        ActiveDragonFX->SetVariableVec3(TEXT("User.Side"), RotQ.GetRightVector());
        ActiveDragonFX->SetVariableVec3(TEXT("User.Up"), RotQ.GetUpVector());
        ActiveDragonFX->SetVariableFloat(TEXT("User.Strength"), 1.0f);
        ActiveDragonFX->SetVariableFloat(TEXT("User.EmissionScale"), 1.0f);

        DragonOcclusionTimer -= DeltaSeconds;
        if (DragonOcclusionTimer <= 0.f)
        {
            DragonOcclusionTimer = 0.12f;
            static const FName RayNames[] = {
                TEXT("User.Ray0"), TEXT("User.Ray1"), TEXT("User.Ray2"), TEXT("User.Ray3"), TEXT("User.Ray4"),
                TEXT("User.Ray5"), TEXT("User.Ray6"), TEXT("User.Ray7"), TEXT("User.Ray8")
            };
            static const FName NormalNames[] = {
                TEXT("User.HitNormal0"), TEXT("User.HitNormal1"), TEXT("User.HitNormal2"), TEXT("User.HitNormal3"), TEXT("User.HitNormal4"),
                TEXT("User.HitNormal5"), TEXT("User.HitNormal6"), TEXT("User.HitNormal7"), TEXT("User.HitNormal8")
            };
            for (int32 I = 0; I < 9; ++I)
            {
                const float Angle = FMath::DegreesToRadians(FMath::Lerp(-ArcDeg * 0.5f, ArcDeg * 0.5f, I / 8.f));
                const FVector Dir = RotQ.RotateVector(FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.));
                FHitResult Hit;
                const bool bBlocked = FireMagic::TraceSurface(this, Origin, Origin + Dir * Radius, Hit, true);
                ActiveDragonFX->SetVariableFloat(RayNames[I], bBlocked ? FMath::Max(0.f, Hit.Distance - 12.f) : Radius);
                ActiveDragonFX->SetVariableVec3(NormalNames[I], bBlocked ? Hit.ImpactNormal.GetSafeNormal() : -Dir);
            }
        }
    }
}

void AVillageElfMage::StopDragonBreathVisuals()
{
    bDragonWasPresented = false;
    if (ActiveDragonLoopAudio)
    {
        ActiveDragonLoopAudio->FadeOut(0.25f, 0.f);
        ActiveDragonLoopAudio = nullptr;
    }
    if (DragonStopSfx && GetWorld())
    {
        ColdSteelSpatialAudio::PlayAtLocation(this, DragonStopSfx, GetStaffCrystalTipWorld(), EColdSteelAudioTier::BowAndMelee, 0.78f);
    }
    if (ActiveDragonFX)
    {
        ActiveDragonFX->SetVariableFloat(TEXT("User.EmissionScale"), 0.f);
        ActiveDragonFX->Deactivate();
        ActiveDragonFX->DestroyComponent();
        ActiveDragonFX = nullptr;
    }
}

void AVillageElfMage::CleanupSpellVisuals()
{
    if (ActiveArmorBodyFX) { ActiveArmorBodyFX->DestroyComponent(); ActiveArmorBodyFX = nullptr; }
    if (ActiveArmorStaffFX) { ActiveArmorStaffFX->DestroyComponent(); ActiveArmorStaffFX = nullptr; }
    if (ActiveDragonLoopAudio) { ActiveDragonLoopAudio->Stop(); ActiveDragonLoopAudio = nullptr; }
    if (ActiveDragonFX) { ActiveDragonFX->DestroyComponent(); ActiveDragonFX = nullptr; }
    bDragonWasPresented = false;
}
