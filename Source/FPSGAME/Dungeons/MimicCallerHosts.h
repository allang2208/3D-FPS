#pragma once

#include "CoreMinimal.h"

/**
 * Runtime host table for the crimson event 「模仿声音的求救者 (mimicCaller)」 side grottos.
 *
 * Loaded once from `Content/ColdSteelData/mimic_caller_hosts.json` (authored by
 * Tools/WorldGeneration/QuarryCavern/MimicCaller/build_mimic_caller_grotto_blender.py).
 * All *Local vectors are ROOM-local cm in the same frame as FTreasureVaultHostSpec
 * (apply with FPlacedRoomPlan::WorldTf). Shell / Terrain replace the host room's catalog
 * "_Shell" / "_Terrain" meshes IN PLACE (same LocalTf); Dressing is spawned with the
 * original "_Shell" entry's transform.
 */
struct FMimicCallerHostSpec
{
	FString Room;
	TCHAR Side = TEXT('L');
	FString ShellPath;
	FString TerrainPath;
	FString DressingPath;

	FVector SideNormalLocal = FVector(0.0, -1.0, 0.0);
	FVector MouthLocal = FVector::ZeroVector;
	double YawDeg = 0.0;
	FVector ObbMinLocal = FVector::ZeroVector;
	FVector ObbMaxLocal = FVector::ZeroVector;

	FVector LairLocal = FVector::ZeroVector;
	double LairYawDeg = 0.0;
	FVector BoulderLocal = FVector::ZeroVector;
	FVector ApproachLocal = FVector::ZeroVector;
	FVector ChamberCenterLocal = FVector::ZeroVector;
	FVector RemainsLocal = FVector::ZeroVector;
	TArray<FVector> NeckPathLocal;
	TArray<FVector> DebrisDropLocal;

	struct FPropAnchor
	{
		FString MeshPath;
		FVector Loc = FVector::ZeroVector;
		FRotator Rot = FRotator::ZeroRotator;
		float Scale = 1.f;
		bool bSolid = false;
	};
	TArray<FPropAnchor> PropAnchors;

	double HismClearRadiusCm = 300.0;
};

namespace MimicCallerHosts
{
	/** Lazily loaded host table (empty when the json has not been authored yet). */
	FPSGAME_API const TArray<FMimicCallerHostSpec>& GetAll();

	/** All variants (L/R) authored for a host room code. */
	FPSGAME_API void FindForRoom(const FString& RoomCode, TArray<int32>& OutIndices);

	FPSGAME_API const FMimicCallerHostSpec* GetByIndex(int32 Index);

	/** Planned asset paths used by the encounter (audio, disguise visuals, remains, hallucination eyes). */
	FPSGAME_API void GatherEncounterAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals);
}
