#pragma once

#include "CoreMinimal.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GroomComponent.h"

/**
 * Unified 5-tier distance lifecycle for all 7 field outposts (15 workers/NPCs + 3 supply wagons):
 *   - Client visual tiers (evaluated against local camera view):
 *       Full          : Near close-up full rendering (LOD0 head/grooms <=9.5m, HWRT <=8m/22m, full tools/VFX/SFX/shadows)
 *       Mid           : Mid-range simplified (auto LOD, Grooms/HWRT off, URO on, shadows kept, distant VFX/SFX skipped)
 *       Far           : Far ultra-simplified silhouette (lowest LOD forced, CastShadow=false, head tick off, tools/props/reins hidden, ~6.6 Hz tick)
 *       HiddenPreload : Beyond visible range inside async warm ring (hidden, preloading or holding during grace)
 *       Unloaded      : Released meshes, anims, grooms, SkinCache, static meshes & streamable handles (0 VRAM / 0 GPU draw calls)
 *   - Server authority tiers (evaluated against ALL connected player pawns for Listen + Dedicated Server):
 *       Active        : Within wake bubble (<=135 m camps / <=150 m wagons) — full AI, doors, ground traces, 3D wagon poses
 *       Dormant       : Beyond sleep bubble (>150 m camps / >165 m wagons) — camp workers paused & DORM_DormantAll;
 *                       wagons run in pure-data scalar mode (DistanceCm += Speed * Dt @ 4 Hz, 0 3D poses, guaranteed warehouse delivery & M-key map).
 */
namespace OutpostLifecycle
{
	enum class EVisualTier : uint8
	{
		Full = 0,
		Mid = 1,
		Far = 2,
		HiddenPreload = 3,
		Unloaded = 4,
	};

	enum class EActorKind : uint8
	{
		Worker = 0, // Humanoid outpost workers, researchers, hunter, fisher, scientist, assistants
		Wagon = 1,  // Horse-drawn timber / stone / iron ore supply wagons
	};

	struct FTierThresholds
	{
		float FullMaxCm;
		float MidMaxCm;
		float FarMaxCm;       // Hide beyond this distance
		float PreloadMaxCm;   // Async warm ring outer edge / unload distance
		float GraceSec;
		float HysteresisCm;
		float AuthorityWakeCm;
		float AuthoritySleepCm;
	};

	/** Reads CVar-backed distance thresholds for either humanoid workers or horse-drawn wagons. */
	FTierThresholds GetThresholds(EActorKind Kind);

	/** Evaluates the client 5-tier visual state with smooth hysteresis and grace-delayed unloading. */
	EVisualTier EvaluateVisualTier(
		EActorKind Kind,
		double NowSec,
		double DistanceCm,
		bool bHasView,
		bool bCurrentlyLoaded,
		EVisualTier CurrentTier,
		bool bForceKeepFull,
		bool bHiddenResting,
		double& InOutLastNeededAt);

	/** Returns true if visual meshes should be hydrated (Full / Mid / Far). */
	inline bool IsVisibleTier(EVisualTier Tier)
	{
		return Tier == EVisualTier::Full || Tier == EVisualTier::Mid || Tier == EVisualTier::Far;
	}

	/** Returns true if any non-spectating player pawn (Listen Host or remote Client) is within RadiusCm (2D). */
	inline bool IsAnyPlayerWithin2D(const UWorld* World, const FVector& Center, double RadiusCm)
	{
		if (!World) return false;
		const double RadSq = FMath::Square(RadiusCm);
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			const APlayerController* PC = It->Get();
			const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
			if (IsValid(Pawn) && FVector::DistSquared2D(Pawn->GetActorLocation(), Center) <= RadSq)
			{
				return true;
			}
		}
		return false;
	}

	/** Evaluates server-side authority wake/sleep with hysteresis across all connected players. */
	inline bool UpdateAuthorityObserved2D(
		const UWorld* World,
		const FVector& Center,
		EActorKind Kind,
		bool bWasObserved)
	{
		const FTierThresholds Cfg = GetThresholds(Kind);
		const double LimitCm = bWasObserved ? double(Cfg.AuthoritySleepCm) : double(Cfg.AuthorityWakeCm);
		return IsAnyPlayerWithin2D(World, Center, LimitCm);
	}

	/** Recommended client actor TickInterval for a given visual tier when not mounted on a moving vehicle. */
	inline float ClientTickIntervalForTier(EVisualTier Tier, bool bMovingOrMounted)
	{
		if (bMovingOrMounted && IsVisibleTier(Tier))
		{
			return (Tier == EVisualTier::Far) ? 0.12f : 0.f;
		}
		switch (Tier)
		{
		case EVisualTier::Full:          return 0.f;
		case EVisualTier::Mid:           return 0.05f;
		case EVisualTier::Far:           return 0.15f;
		case EVisualTier::HiddenPreload: return 0.35f;
		default:                         return 0.50f;
		}
	}

	/** Returns lowest available ForcedLOD index (1-based for UE SetForcedLOD) for a skeletal mesh, or 0 if single-LOD. */
	inline int32 LowestForcedLodFor(const USkeletalMeshComponent* Comp)
	{
		if (!Comp) return 0;
		const USkeletalMesh* Mesh = Comp->GetSkeletalMeshAsset();
		if (!Mesh) return 0;
		const int32 NumLods = Mesh->GetLODNum();
		return (NumLods > 1) ? NumLods : 0;
	}

	/**
	 * Applies unified Mid/Far simplification flags to a humanoid worker/NPC's meshes:
	 *   - Full: normal LOD, CastShadow=true, HeadMesh tick enabled (if present), URO controlled by near-detail.
	 *   - Mid : auto LOD (ForcedLOD=0), CastShadow=true, Body/Workwear URO=true, HeadMesh tick enabled.
	 *   - Far : forced lowest LOD, CastShadow=false, Body/Workwear URO=true, HeadMesh tick disabled & forced lowest LOD.
	 */
	inline void ApplyHumanoidTierDetail(
		EVisualTier Tier,
		USkeletalMeshComponent* BodyMesh,
		USkeletalMeshComponent* WorkwearMesh,
		USkeletalMeshComponent* HeadMesh,
		const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
		bool bVisible,
		bool bAllowRT,
		bool bMountedMoving)
	{
		const bool bShow = bVisible && IsVisibleTier(Tier);
		const bool bFar = (Tier == EVisualTier::Far);
		const bool bMidOrFar = (Tier == EVisualTier::Mid || bFar);
		const bool bShadows = bShow && !bFar;
		const auto DesiredAnimTick = (bMountedMoving && Tier == EVisualTier::Full && bShow)
			? EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
			: EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;

		auto ConfigureSkel = [&](USkeletalMeshComponent* Comp, bool bIsHead)
		{
			if (!Comp || !Comp->GetSkeletalMeshAsset()) return;
			const bool bWantTick = bShow && (!bIsHead || !bFar);
			if (Comp->IsComponentTickEnabled() != bWantTick && (Comp == BodyMesh || Comp == HeadMesh))
			{
				Comp->SetComponentTickEnabled(bWantTick);
			}
			if (Comp->CastShadow != bShadows)
			{
				Comp->SetCastShadow(bShadows);
			}
			const bool bWantURO = bIsHead ? bFar : (bMidOrFar || (!bAllowRT && !bMountedMoving));
			if (Comp->bEnableUpdateRateOptimizations != bWantURO)
			{
				Comp->bEnableUpdateRateOptimizations = bWantURO;
			}
			if (Comp->VisibilityBasedAnimTickOption != DesiredAnimTick)
			{
				Comp->VisibilityBasedAnimTickOption = DesiredAnimTick;
			}
			// Do not clobber HeadMesh ForcedLOD when Full/Mid (UpdateWorkerHeadDetail manages Head LOD0<=12.5m).
			if (!bIsHead)
			{
				const int32 DesiredLod = bFar ? LowestForcedLodFor(Comp) : 0;
				if (Comp->GetForcedLOD() != DesiredLod)
				{
					Comp->SetForcedLOD(DesiredLod);
				}
			}
			else if (bFar)
			{
				const int32 DesiredHeadLod = LowestForcedLodFor(Comp);
				if (Comp->GetForcedLOD() != DesiredHeadLod)
				{
					Comp->SetForcedLOD(DesiredHeadLod);
				}
			}
		};

		ConfigureSkel(BodyMesh, false);
		ConfigureSkel(WorkwearMesh, false);
		ConfigureSkel(HeadMesh, true);

		if (bFar || !bShow)
		{
			for (const TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
			{
				if (IsValid(Groom) && (Groom->IsVisible() || !Groom->bHiddenInGame || Groom->IsComponentTickEnabled()))
				{
					Groom->SetVisibility(false);
					Groom->SetHiddenInGame(true);
					Groom->SetComponentTickEnabled(false);
				}
			}
		}
	}

	/** Unified server dormancy toggle for outpost actors (never forces dormancy on clients). */
	inline void SetActorAuthorityDormant(AActor* Actor, bool bDormant)
	{
		if (!IsValid(Actor) || !Actor->HasAuthority()) return;
		const ENetDormancy Desired = bDormant ? DORM_DormantAll : DORM_Awake;
		if (Actor->NetDormancy != Desired)
		{
			Actor->SetNetDormancy(Desired);
			if (!bDormant)
			{
				Actor->ForceNetUpdate();
			}
		}
	}
}
