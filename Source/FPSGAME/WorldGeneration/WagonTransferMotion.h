#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "GameFramework/Actor.h"
#include "Components/PrimitiveComponent.h"
#include "EngineUtils.h"

/**
 * Shared deterministic wagon boarding / alighting kinematics for all 3 camp drivers
 * (LumberMill, Quarry, IronMine) and the Witch's Hut Field Researcher.
 *
 * Matches Tools/WorldGeneration/ForestVillage/author_wagon_transfer_anims.py 1:1 to 0.01 mm so
 * Host and Multiplayer Clients evaluate the exact same wagon-local step-up/step-down trajectory
 * locked in phase with the 60fps analytical-IK UAnimSequence clips (zero floating, zero wheel clip).
 */
enum class EWagonTransferMode : uint8
{
    Seated = 0,
    BoardLeft = 1,   // Climb aboard from wagon Left (-Y) side onto seat
    BoardRight = 2,  // Climb aboard from wagon Right (+Y) side onto seat
    AlightLeft = 3,  // Step down from seat onto wagon Left (-Y) ground staging spot
    AlightRight = 4, // Step down from seat onto wagon Right (+Y) ground staging spot
};

namespace WagonTransfer
{
    inline constexpr float BoardDurationSec = 1.80f;
    inline constexpr float AlightDurationSec = 1.60f;

    // Aligned cleanly with the open oak footboard gap ahead of the rear guard and clear of the front wheel,
    // centered in the 1.04 m Bay 1<->Bay 2 & Bay 2<->Bay 3 pedestrian walkways (half-spacing = 134 cm).
    inline constexpr double GroundStageXCm = 128.0;
    inline constexpr double GroundStageLateralCm = 134.0;
    inline constexpr double GroundCapsuleHalfHeightCm = 88.0;
    inline constexpr double SeatLocalOffsetXCm = -6.0;
    inline constexpr double SeatLocalOffsetZCm = 37.0;
    inline constexpr double HubStandCapsuleZCm = 132.0;

    inline bool IsTransferring(EWagonTransferMode Mode)
    {
        return Mode != EWagonTransferMode::Seated;
    }

    inline bool IsBoarding(EWagonTransferMode Mode)
    {
        return Mode == EWagonTransferMode::BoardLeft || Mode == EWagonTransferMode::BoardRight;
    }

    inline bool IsAlighting(EWagonTransferMode Mode)
    {
        return Mode == EWagonTransferMode::AlightLeft || Mode == EWagonTransferMode::AlightRight;
    }

    inline bool IsRightSide(EWagonTransferMode Mode)
    {
        return Mode == EWagonTransferMode::BoardRight || Mode == EWagonTransferMode::AlightRight;
    }

    inline float DurationFor(EWagonTransferMode Mode)
    {
        return IsAlighting(Mode) ? AlightDurationSec : BoardDurationSec;
    }

    inline double SmoothStep(double A, double B, double X)
    {
        if (FMath::Abs(B - A) < 1e-8) return X >= B ? 1.0 : 0.0;
        const double T = FMath::Clamp((X - A) / (B - A), 0.0, 1.0);
        return T * T * (3.0 - 2.0 * T);
    }

    inline double SmootherStep(double A, double B, double X)
    {
        if (FMath::Abs(B - A) < 1e-8) return X >= B ? 1.0 : 0.0;
        const double T = FMath::Clamp((X - A) / (B - A), 0.0, 1.0);
        return T * T * T * (T * (T * 6.0 - 15.0) + 10.0);
    }

    inline bool ChooseRightSide(const AActor* Wagon, const FVector& ReferenceWorldPoint)
    {
        if (!IsValid(Wagon)) return false;
        const FVector LocalPt = Wagon->GetActorTransform().InverseTransformPosition(ReferenceWorldPoint);
        return LocalPt.Y >= 0.0;
    }

    inline FVector ComputeGroundStagingXYWorld(const AActor* Wagon, bool bRightSide)
    {
        if (!IsValid(Wagon)) return FVector::ZeroVector;
        const double SideSign = bRightSide ? 1.0 : -1.0;
        return Wagon->GetActorTransform().TransformPosition(FVector(GroundStageXCm, SideSign * GroundStageLateralCm, 0.0));
    }

    inline void ComputeGroundStagingPose(const AActor* Wagon, bool bRightSide, double GroundZWorld, FVector& OutWorldLoc, FRotator& OutWorldRot)
    {
        if (!IsValid(Wagon))
        {
            OutWorldLoc = FVector::ZeroVector;
            OutWorldRot = FRotator::ZeroRotator;
            return;
        }
        const double SideSign = bRightSide ? 1.0 : -1.0;
        const FTransform WagonTf = Wagon->GetActorTransform();
        const FVector WorldXY = WagonTf.TransformPosition(FVector(GroundStageXCm, SideSign * GroundStageLateralCm, 0.0));
        OutWorldLoc = FVector(WorldXY.X, WorldXY.Y, GroundZWorld + GroundCapsuleHalfHeightCm);
        const float LocalYaw = static_cast<float>(-SideSign * 90.0);
        const FQuat WorldQ = WagonTf.GetRotation() * FQuat(FRotator(0.f, LocalYaw, 0.f));
        OutWorldRot = FRotator(0.f, WorldQ.Rotator().Yaw, 0.f);
    }

    /**
     * Evaluate exact world Actor location & rotation during Seated, BoardLeft/Right, or AlightLeft/Right.
     * GroundZWorld is terrain height directly beneath ComputeGroundStagingXYWorld(Wagon, IsRightSide(Mode)).
     */
    inline void EvalWorldPose(
        const AActor* Wagon,
        const USceneComponent* SeatAnchor,
        EWagonTransferMode Mode,
        float ElapsedSec,
        double GroundZWorld,
        FVector& OutWorldLoc,
        FRotator& OutWorldRot,
        double SeatOffsetZ = SeatLocalOffsetZCm)
    {
        if (!IsValid(Wagon) || !IsValid(SeatAnchor))
        {
            OutWorldLoc = FVector::ZeroVector;
            OutWorldRot = FRotator::ZeroRotator;
            return;
        }

        const FTransform SeatTf = SeatAnchor->GetComponentTransform();
        if (Mode == EWagonTransferMode::Seated)
        {
            OutWorldLoc = SeatTf.TransformPosition(FVector(SeatLocalOffsetXCm, 0.0, SeatOffsetZ));
            OutWorldRot = SeatTf.GetRotation().Rotator();
            return;
        }

        const FTransform WagonTf = Wagon->GetActorTransform();
        const FVector SeatLocal = WagonTf.InverseTransformPosition(SeatTf.TransformPosition(FVector(SeatLocalOffsetXCm, 0.0, SeatOffsetZ)));
        const double SideSign = IsRightSide(Mode) ? 1.0 : -1.0;
        const float Dur = DurationFor(Mode);
        const double RawT = FMath::Clamp(double(ElapsedSec) / double(FMath::Max(Dur, 0.05f)), 0.0, 1.0);
        const double U = IsAlighting(Mode) ? (1.0 - RawT) : RawT;

        const double YGround = SideSign * GroundStageLateralCm;
        const double LocalGroundZ = GroundZWorld - WagonTf.GetLocation().Z;
        const double ZGround = LocalGroundZ + GroundCapsuleHalfHeightCm;
        const double YawGround = -SideSign * 90.0;

        // 3-stage biomechanical Y: ground staging (134) -> step in beside wheel (100) -> hub stand (66) -> bench seat
        const double WY1 = SmootherStep(0.02, 0.24, U);
        const double WY2 = SmootherStep(0.28, 0.58, U);
        const double WY3 = SmootherStep(0.58, 0.88, U);
        const double YStepIn = SideSign * 100.0;
        const double YHubStand = SideSign * 66.0;
        const double LocalY = YGround + (YStepIn - YGround) * WY1 + (YHubStand - YStepIn) * WY2 + (SeatLocal.Y - YHubStand) * WY3;

        const double WXFwd = SmoothStep(0.18, 0.62, U);
        const double WXBack = SmoothStep(0.66, 0.94, U);
        const double LocalX = GroundStageXCm + 8.0 * FMath::Sin(UE_PI * WXFwd) + (SeatLocal.X - GroundStageXCm) * WXBack;

        // 2-stage Z: ground (88) -> wheel-hub stand (132) -> crouched bench settle (SeatLocal.Z)
        const double WZ1 = SmootherStep(0.26, 0.56, U);
        const double WZ2 = SmootherStep(0.56, 0.84, U);
        const double ZHub = LocalGroundZ + HubStandCapsuleZCm;
        const double LocalZ = ZGround + (ZHub - ZGround) * WZ1 + (SeatLocal.Z - ZHub) * WZ2;

        const double WYaw = SmootherStep(0.60, 0.90, U);
        const float LocalYaw = static_cast<float>(YawGround * (1.0 - WYaw));

        OutWorldLoc = WagonTf.TransformPosition(FVector(LocalX, LocalY, LocalZ));
        const FQuat WorldQ = WagonTf.GetRotation() * FQuat(FRotator(0.f, LocalYaw, 0.f));
        // Keep actor upright while standing/stepping on ground, matching wagon pitch smoothly once seated on the bench.
        const FRotator SeatRot = SeatTf.GetRotation().Rotator();
        const float UprightWeight = static_cast<float>(SmoothStep(0.65, 0.95, U));
        OutWorldRot = FRotator(SeatRot.Pitch * UprightWeight, WorldQ.Rotator().Yaw, SeatRot.Roll * UprightWeight);
    }

    inline FName GetWagonActorTag()
    {
        static const FName Tag(TEXT("SupplyWagon"));
        return Tag;
    }

    inline FName GetWagonNpcActorTag()
    {
        static const FName Tag(TEXT("SupplyWagonNpc"));
        return Tag;
    }

    /**
     * Zero mutual collision volume between supply wagons and wagon-riding/driving NPCs
     * (Wagon<->Wagon, Wagon<->WagonNPC, WagonNPC<->WagonNPC) across Authority, Dedicated Server & Clients,
     * while preserving full ECC_Pawn / ECC_Visibility collision for players and monsters.
     */
    inline void ApplyMutualCollisionIgnore(AActor* ActorA, AActor* ActorB)
    {
        if (!IsValid(ActorA) || !IsValid(ActorB) || ActorA == ActorB)
        {
            return;
        }
        TInlineComponentArray<UPrimitiveComponent*, 24> CompsA;
        TInlineComponentArray<UPrimitiveComponent*, 24> CompsB;
        ActorA->GetComponents<UPrimitiveComponent>(CompsA);
        ActorB->GetComponents<UPrimitiveComponent>(CompsB);
        for (UPrimitiveComponent* CompA : CompsA)
        {
            if (IsValid(CompA))
            {
                CompA->IgnoreActorWhenMoving(ActorB, true);
            }
        }
        for (UPrimitiveComponent* CompB : CompsB)
        {
            if (IsValid(CompB))
            {
                CompB->IgnoreActorWhenMoving(ActorA, true);
            }
        }
    }

    /**
     * Tag a supply wagon or wagon-commuting NPC on BeginPlay and register bidirectional
     * MoveIgnoreActor pairs against every existing supply wagon & wagon NPC in the world.
     * Safe to invoke unconditionally on Authority, Dedicated Server, and Multiplayer Clients.
     */
    inline void RegisterWagonOrNpcCollisionIgnore(AActor* SelfActor, bool bIsWagon)
    {
        if (!IsValid(SelfActor))
        {
            return;
        }
        const FName WagonTag = GetWagonActorTag();
        const FName NpcTag = GetWagonNpcActorTag();
        SelfActor->Tags.AddUnique(bIsWagon ? WagonTag : NpcTag);

        UWorld* World = SelfActor->GetWorld();
        if (!World)
        {
            return;
        }
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            AActor* Other = *It;
            if (!IsValid(Other) || Other == SelfActor || Other->IsActorBeingDestroyed())
            {
                continue;
            }
            if (Other->ActorHasTag(WagonTag) || Other->ActorHasTag(NpcTag))
            {
                ApplyMutualCollisionIgnore(SelfActor, Other);
            }
        }
    }

    /**
     * Deadlock-free 2D same-direction convoy anti-overlap check for the 3 camp wagons sharing East Gate & Village Main Street.
     * Opposing or crossing wagons (Dot(Fwd, OtherFwd) < 0.65) NEVER yield to each other and pass straight through
     * with zero mutual collision volume along their scheduled routes (eliminating East Gate head-on deadlocks).
     * For strictly same-direction wagons, uses the symmetric shared tangent (Fwd + OtherFwd) so Along(A,B) == -Along(B,A),
     * forming a strict partial order (Quarry=0, IronMine=1, LumberMill=2) that is mathematically deadlock-free.
     */
    inline bool ShouldYieldToMovingWagon2D(
        const AActor* SelfWagon,
        const AActor* OtherWagon,
        int32 SelfPriority,
        int32 OtherPriority,
        double ClearAheadCm = 1350.0,
        double LaneHalfWidthCm = 420.0)
    {
        if (!IsValid(SelfWagon) || !IsValid(OtherWagon) || SelfWagon == OtherWagon)
        {
            return false;
        }
        const FVector2D Fwd = FVector2D(SelfWagon->GetActorForwardVector()).GetSafeNormal();
        const FVector2D OtherFwd = FVector2D(OtherWagon->GetActorForwardVector()).GetSafeNormal();
        if (Fwd.SizeSquared() < 0.25 || OtherFwd.SizeSquared() < 0.25)
        {
            return false;
        }
        // Opposing (incoming vs outgoing at East Gate) or crossing wagons never yield to each other.
        if (FVector2D::DotProduct(Fwd, OtherFwd) < 0.65)
        {
            return false;
        }
        const FVector2D SharedDir = (Fwd + OtherFwd).GetSafeNormal();
        if (SharedDir.SizeSquared() < 0.25)
        {
            return false;
        }
        const FVector2D Delta(OtherWagon->GetActorLocation() - SelfWagon->GetActorLocation());
        const double Along = FVector2D::DotProduct(Delta, SharedDir);
        const double Across = FMath::Abs(Delta.X * (-SharedDir.Y) + Delta.Y * SharedDir.X);
        if (Across > LaneHalfWidthCm)
        {
            return false;
        }
        if (Along > 80.0 && Along < ClearAheadCm)
        {
            return true;
        }
        if (FMath::Abs(Along) <= 80.0 && SelfPriority > OtherPriority)
        {
            return true;
        }
        return false;
    }
} // namespace WagonTransfer
