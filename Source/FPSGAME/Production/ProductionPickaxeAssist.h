#pragma once

#include "CoreMinimal.h"
#include "ProductionResource.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/HitResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"

namespace ProductionPickaxeAssist
{
/**
 * Standing pickaxe harvest assist shared identically by client swing (ProductionAxeContact),
 * multiplayer authority (ColdSteelHarvestAuthority), and top Target HUD readout (ColdSteelHUDNavigation).
 *
 * Decouples pickaxe strike detection from tight raw rock collision & eye-level rays so ANY current or
 * future harvestable stone, rubble, ore vein, river cobble, or cavern crystal can be mined reliably
 * while standing and facing it (no crouching or pixel-aiming required), while walls stay solid blockers.
 */
inline bool FindStandingPickaxeTarget(
    UWorld* World,
    const AActor* IgnoreActor,
    const FVector& Eye,
    const FVector& RawForward,
    float ReachCM,
    float ExtraSweepRadiusCM,
    bool bRequirePickaxeTool,
    FHitResult& OutHit,
    FProductionResource& OutResource,
    FString& OutReason)
{
    if (!World || ReachCM <= 0.f) return false;
    const FVector Forward = RawForward.GetSafeNormal();
    if (Forward.IsNearlyZero()) return false;

    const FCollisionQueryParams Query(SCENE_QUERY_STAT(ProductionPickaxeAssist), false, IgnoreActor);
    const FCollisionObjectQueryParams AllObjs(FCollisionObjectQueryParams::AllObjects);

    double FeetZ = Eye.Z - 160.0;
    if (const auto* Char = Cast<ACharacter>(IgnoreActor))
    {
        if (const auto* Capsule = Char->GetCapsuleComponent())
        {
            FeetZ = Char->GetActorLocation().Z - static_cast<double>(Capsule->GetScaledCapsuleHalfHeight());
        }
    }
    const FVector Waist(Eye.X, Eye.Y, FeetZ + 85.0);
    const FVector HorizFwd = FVector(Forward.X, Forward.Y, 0.0).GetSafeNormal();

    TArray<FHitResult> Candidates;
    // Band A: Forgiving eye-line sphere sweep (wall-mounted ore veins & mid-height boulders).
    {
        const float AimRadius = FMath::Clamp(FMath::Max(38.f, ExtraSweepRadiusCM), 38.f, 84.f);
        TArray<FHitResult> BandA;
        World->SweepMultiByObjectType(BandA, Eye, Eye + Forward * ReachCM, FQuat::Identity,
            AllObjs, FCollisionShape::MakeSphere(AimRadius), Query);
        Candidates.Append(MoveTemp(BandA));
    }

    // Band B: Standing ground-to-shoulder forward corridor sweep so low rubble, river cobbles,
    // and ground ore outcrops are struck effortlessly without crouching.
    if (!HorizFwd.IsNearlyZero() && Forward.Z <= 0.48)
    {
        const FVector StartLow(Eye.X, Eye.Y, FeetZ + 68.0);
        const FVector EndLow = StartLow + HorizFwd * ReachCM;
        TArray<FHitResult> BandB;
        World->SweepMultiByObjectType(BandB, StartLow, EndLow, FQuat::Identity,
            AllObjs, FCollisionShape::MakeCapsule(58.f, 78.f), Query);
        Candidates.Append(MoveTemp(BandB));
    }

    if (Candidates.IsEmpty()) return false;

    auto SameTarget = [](const FHitResult& A, const FHitResult& B) -> bool
    {
        return A.GetComponent() == B.GetComponent() && A.Item == B.Item;
    };

    TSet<TPair<const UPrimitiveComponent*, int32>> Seen;
    bool bFound = false;
    double BestScore = MAX_dbl;

    for (FHitResult Candidate : Candidates)
    {
        const UPrimitiveComponent* Comp = Candidate.GetComponent();
        if (!Comp || Cast<APawn>(Candidate.GetActor())) continue;
        if (Comp->ComponentHasTag(TEXT("MonsterCameraGuard"))) continue;

        const TPair<const UPrimitiveComponent*, int32> Key(Comp, Candidate.Item);
        if (Seen.Contains(Key)) continue;
        Seen.Add(Key);

        FProductionResource Trial;
        FString TrialReason;
        if (!FProductionResource::ResolveHit(World, Candidate, Trial, TrialReason))
        {
            if (!TrialReason.IsEmpty() && OutReason.IsEmpty()) OutReason = TrialReason;
            continue;
        }
        if (Trial.Id.IsEmpty()) continue;
        const bool bIsPickaxeNode = (Trial.RequiredTool == TEXT("pickaxe")) || (Trial.Layer == 1);
        if (!bIsPickaxeNode) continue;
        if (bRequirePickaxeTool && Trial.RequiredTool != TEXT("pickaxe")) continue;

        // Compute reliable rock surface point even when standing directly against/over a low boulder.
        FVector SurfacePt = Candidate.ImpactPoint;
        if (Candidate.bStartPenetrating || SurfacePt.IsNearlyZero())
        {
            FVector Center = Comp->GetBounds().Origin;
            if (const auto* Instances = Cast<UInstancedStaticMeshComponent>(Comp))
            {
                FTransform InstTf;
                if (Instances->GetInstanceTransform(Candidate.Item, InstTf, true))
                {
                    Center = InstTf.GetLocation();
                    if (const UStaticMesh* SM = Instances->GetStaticMesh())
                    {
                        const FBox LocalBox = SM->GetBoundingBox();
                        Center = InstTf.TransformPosition(LocalBox.GetCenter());
                    }
                }
            }
            FHitResult Probe;
            if (World->LineTraceSingleByChannel(Probe, Eye, Center, ECC_Visibility, Query) && SameTarget(Probe, Candidate))
            {
                Candidate = Probe;
                SurfacePt = Probe.ImpactPoint;
            }
            else
            {
                SurfacePt = Center;
                Candidate.ImpactPoint = Center;
                Candidate.Location = Center;
                Candidate.ImpactNormal = (Eye - Center).GetSafeNormal();
            }
        }

        const FVector DeltaEye = SurfacePt - Eye;
        const FVector2D Delta2D(DeltaEye.X, DeltaEye.Y);
        const double Dist2D = Delta2D.Size();
        const double WaistDist = FVector::Distance(Waist, SurfacePt);
        if (Dist2D > static_cast<double>(ReachCM) + 20.0 || WaistDist > static_cast<double>(ReachCM) + 42.0)
        {
            continue;
        }

        // Facing cone check: must be roughly in front of where the player is looking.
        double Dot2D = 1.0;
        if (Dist2D > 20.0 && !HorizFwd.IsNearlyZero())
        {
            Dot2D = FVector2D::DotProduct(Delta2D / Dist2D, FVector2D(HorizFwd.X, HorizFwd.Y));
            const double MinDot = (Dist2D < 115.0) ? 0.48 : 0.76; // ~40° cone, wider right at player's feet
            if (Dot2D < MinDot) continue;
        }

        // Anti-wall-hack line-of-sight verification from Eye to rock surface (or upper crown).
        auto HasClearLine = [&](const FVector& TargetPt) -> bool
        {
            FHitResult Cover;
            const FVector Dir = (TargetPt - Eye).GetSafeNormal();
            if (!World->LineTraceSingleByChannel(Cover, Eye, TargetPt + Dir * 4.0, ECC_Visibility, Query))
            {
                return true;
            }
            return SameTarget(Cover, Candidate);
        };
        if (!HasClearLine(SurfacePt) && !HasClearLine(SurfacePt + FVector(0.0, 0.0, 18.0)))
        {
            continue;
        }

        // Prefer the rock most aligned with player's horizontal facing & closest to crosshair.
        const double CrosshairMiss = (DeltaEye - Forward * FMath::Max(0.0, FVector::DotProduct(DeltaEye, Forward))).SizeSquared();
        const double HorizLateral = Dist2D * FMath::Sqrt(FMath::Max(0.0, 1.0 - Dot2D * Dot2D));
        const double Score = HorizLateral * HorizLateral * 1.4 + CrosshairMiss * 0.25 + Dist2D * Dist2D * 0.12;
        if (Score >= BestScore) continue;

        BestScore = Score;
        bFound = true;
        OutHit = Candidate;
        OutHit.TraceStart = Eye;
        OutHit.TraceEnd = Eye + Forward * ReachCM;
        OutHit.ImpactPoint = SurfacePt;
        OutHit.Location = SurfacePt;
        OutHit.Distance = static_cast<float>(FVector::Distance(Eye, SurfacePt));
        OutResource = MoveTemp(Trial);
    }

    return bFound;
}
}
