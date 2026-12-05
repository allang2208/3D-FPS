#include "MineCavernDungeonGenerator.h"
#include "DungeonEventPoolRouter.h"
#include "DungeonRandomEventNode.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SplineMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/StaticMesh.h"
#include "Engine/TargetPoint.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "NavMesh/NavMeshBoundsVolume.h"
#include "NavigationSystem.h"
#include "Net/UnrealNetwork.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#if WITH_EDITOR
#include "StaticMeshCompiler.h"
#endif

namespace MineCavernGen
{
static const FName GeneratedActorTag(TEXT("MineCavern.Generated"));

struct FSocketSpec
{
	FVector Pos = FVector::ZeroVector;
	double YawDeg = 0.0;
};

struct FTransformSpec
{
	FVector Loc = FVector::ZeroVector;
	FRotator Rot = FRotator::ZeroRotator;
	FVector Scale = FVector::OneVector;

	FTransform ToTransform() const { return FTransform(Rot, Loc, Scale); }
};

struct FMeshItemSpec
{
	FString Label;
	FString MeshPath;
	FTransformSpec LocalTf;
	TArray<FString> MatOverrides;
	bool bSolid = true;
	bool bCastShadow = true;
	bool bAffectDF = true;
	bool bIsVfx = false;
	TArray<FString> Tags;
};

struct FHismGroupSpec
{
	FString MeshPath;
	TArray<FString> MatOverrides;
	bool bSolid = false;
	bool bCastShadow = false;
	TArray<FTransformSpec> Instances;
};

struct FLightItemSpec
{
	FString Label;
	FVector Loc = FVector::ZeroVector;
	float Intensity = 14.0f;
	float Radius = 1400.0f;
	float FalloffExp = 6.4f;
	FColor Color = FColor(168, 186, 210, 255);
	float SourceRadius = 150.0f;
	float SoftSourceRadius = 210.0f;
	float InvExp = 0.76f;
	float SpecScale = 0.16f;
	float MaxDraw = 5400.0f;
	float FadeRange = 1100.0f;
};

struct FRoomSpec
{
	FString Id;
	FString Code;
	FString Name;
	FString Role;
	FString Tier;
	int32 AreaM2 = 160;
	bool bHasExit = true;
	FSocketSpec EntrySocket;
	FSocketSpec ExitSocket;
	FVector BoundsMin = FVector::ZeroVector;
	FVector BoundsMax = FVector::ZeroVector;
	TArray<FMeshItemSpec> Meshes;
	TArray<FHismGroupSpec> HismGroups;
	TArray<FLightItemSpec> Lights;
	TMap<FString, FVector> EventAnchors;
};

struct FObbSegSpec
{
	FVector Center = FVector::ZeroVector;
	double YawDeg = 0.0;
	FVector Half = FVector(120.0, 345.0, 290.0);
};

struct FTunnelModuleSpec
{
	FString Code;
	FString Name;
	FString Archetype;
	double ArcLengthCm = 1400.0;
	double MinRadiusCm = 2000.0;
	double MaxSlopeDeg = 2.0;
	FSocketSpec EntrySocket;
	FSocketSpec ExitSocket;
	TArray<FObbSegSpec> ObbSegments;
	TArray<FMeshItemSpec> Meshes;
	TArray<FHismGroupSpec> HismGroups;
	TArray<FLightItemSpec> Lights;
	FVector QaCamEye = FVector::ZeroVector;
	FVector QaCamTgt = FVector::ZeroVector;
	TArray<FVector> SamplePts;
};

struct FCatalogData
{
	FSocketSpec RootEntrySocket;
	FString TunnelSegmentMeshPath;
	double TunnelSegmentLengthCm = 400.0;
	FString PortalCollarMeshPath;
	TArray<FBox> ReservedEntryBoxes;
	TArray<FTunnelModuleSpec> TunnelModules;
	TArray<FRoomSpec> SmallRooms;
	FRoomSpec FixedTheme1;
	TArray<FRoomSpec> FixedTheme2Pool;
	FRoomSpec BossRoom;
	bool bValid = false;
};

// =============================================================================
// 3D Oriented Bounding Box (OBB) with Exact 15-Axis SAT Intersection Test
// =============================================================================
struct FObb3D
{
	FVector Center = FVector::ZeroVector;
	FVector Axes[3] = { FVector::ForwardVector, FVector::RightVector, FVector::UpVector };
	FVector HalfExtents = FVector::ZeroVector;
	FBox WorldAabb = FBox(EForceInit::ForceInit);
	int32 OwnerTag = -1; // >=0 for rooms, <0 for reserved (-1000) or tunnels

	static FObb3D FromLocalBoxAndTransform(const FVector& LocalMin, const FVector& LocalMax,
	                                       const FTransform& WorldTf, double PadXY, double PadZ, int32 InOwner)
	{
		const FVector LocCenter = 0.5 * (LocalMin + LocalMax);
		const FVector LocHalf = 0.5 * (LocalMax - LocalMin) + FVector(PadXY, PadXY, PadZ);
		FObb3D O;
		O.Center = WorldTf.TransformPosition(LocCenter);
		O.Axes[0] = WorldTf.GetUnitAxis(EAxis::X);
		O.Axes[1] = WorldTf.GetUnitAxis(EAxis::Y);
		O.Axes[2] = WorldTf.GetUnitAxis(EAxis::Z);
		O.HalfExtents = LocHalf;
		O.OwnerTag = InOwner;

		// Conservative world AABB for fast broad-phase rejection
		FVector ExtW(
			FMath::Abs(O.Axes[0].X) * LocHalf.X + FMath::Abs(O.Axes[1].X) * LocHalf.Y + FMath::Abs(O.Axes[2].X) * LocHalf.Z,
			FMath::Abs(O.Axes[0].Y) * LocHalf.X + FMath::Abs(O.Axes[1].Y) * LocHalf.Y + FMath::Abs(O.Axes[2].Y) * LocHalf.Z,
			FMath::Abs(O.Axes[0].Z) * LocHalf.X + FMath::Abs(O.Axes[1].Z) * LocHalf.Y + FMath::Abs(O.Axes[2].Z) * LocHalf.Z);
		O.WorldAabb = FBox(O.Center - ExtW, O.Center + ExtW);
		return O;
	}

	static FObb3D FromWorldBox(const FBox& B, int32 InOwner)
	{
		FObb3D O;
		O.Center = B.GetCenter();
		O.HalfExtents = B.GetExtent();
		O.WorldAabb = B;
		O.OwnerTag = InOwner;
		return O;
	}

	static bool Intersects(const FObb3D& A, const FObb3D& B)
	{
		if (!A.WorldAabb.Intersect(B.WorldAabb))
		{
			return false;
		}
		const FVector T = B.Center - A.Center;
		double R[3][3], AbsR[3][3];
		for (int32 i = 0; i < 3; ++i)
		{
			for (int32 j = 0; j < 3; ++j)
			{
				R[i][j] = FVector::DotProduct(A.Axes[i], B.Axes[j]);
				AbsR[i][j] = FMath::Abs(R[i][j]) + 1e-6;
			}
		}
		const double tA[3] = {
			FVector::DotProduct(T, A.Axes[0]),
			FVector::DotProduct(T, A.Axes[1]),
			FVector::DotProduct(T, A.Axes[2])
		};
		const double aE[3] = { A.HalfExtents.X, A.HalfExtents.Y, A.HalfExtents.Z };
		const double bE[3] = { B.HalfExtents.X, B.HalfExtents.Y, B.HalfExtents.Z };

		// 3 axes of A
		for (int32 i = 0; i < 3; ++i)
		{
			const double ra = aE[i];
			const double rb = bE[0] * AbsR[i][0] + bE[1] * AbsR[i][1] + bE[2] * AbsR[i][2];
			if (FMath::Abs(tA[i]) > ra + rb)
			{
				return false;
			}
		}
		// 3 axes of B
		for (int32 j = 0; j < 3; ++j)
		{
			const double ra = aE[0] * AbsR[0][j] + aE[1] * AbsR[1][j] + aE[2] * AbsR[2][j];
			const double rb = bE[j];
			const double tB = FMath::Abs(tA[0] * R[0][j] + tA[1] * R[1][j] + tA[2] * R[2][j]);
			if (tB > ra + rb)
			{
				return false;
			}
		}
		// 9 cross-product axes A_i x B_j
		for (int32 i = 0; i < 3; ++i)
		{
			const int32 i1 = (i + 1) % 3;
			const int32 i2 = (i + 2) % 3;
			for (int32 j = 0; j < 3; ++j)
			{
				const int32 j1 = (j + 1) % 3;
				const int32 j2 = (j + 2) % 3;
				const double ra = aE[i1] * AbsR[i2][j] + aE[i2] * AbsR[i1][j];
				const double rb = bE[j1] * AbsR[i][j2] + bE[j2] * AbsR[i][j1];
				const double tProj = FMath::Abs(tA[i2] * R[i1][j] - tA[i1] * R[i2][j]);
				if (tProj > ra + rb)
				{
					return false;
				}
			}
		}
		return true;
	}
};

// =============================================================================
// Cubic Bezier Subterranean Curved & Sloped Corridor Representation
// =============================================================================
struct FCurvedTunnelPlan
{
	const FTunnelModuleSpec* ModuleSpec = nullptr;
	FTransform WorldTf = FTransform::Identity;
	FString Code;
	FString Archetype;
	FVector B0 = FVector::ZeroVector;
	FVector B1 = FVector::ZeroVector;
	FVector B2 = FVector::ZeroVector;
	FVector B3 = FVector::ZeroVector;
	double StartYawDeg = 0.0;
	double EndYawDeg = 0.0;
	double ArcLengthCm = 0.0;
	double MinHorizRadiusCm = 99999.0;
	double MaxSlopeDeg = 0.0;
	TArray<FObb3D> ObbChain;

	FVector EvalPos(double t) const
	{
		const double u = 1.0 - t;
		return (u * u * u) * B0 + (3.0 * u * u * t) * B1 + (3.0 * u * t * t) * B2 + (t * t * t) * B3;
	}

	FVector EvalDeriv(double t) const
	{
		const double u = 1.0 - t;
		return 3.0 * u * u * (B1 - B0) + 6.0 * u * t * (B2 - B1) + 3.0 * t * t * (B3 - B2);
	}

	FVector EvalSecondDeriv(double t) const
	{
		const double u = 1.0 - t;
		return 6.0 * u * (B2 - 2.0 * B1 + B0) + 6.0 * t * (B3 - 2.0 * B2 + B1);
	}
};

struct FPlacedRoomPlan
{
	const FRoomSpec* Spec = nullptr;
	FString SegmentTag; // "SegA", "Fixed1", "SegB", "Fixed2", "SegC", "StageBoss"
	FTransform WorldTf = FTransform::Identity;
	FSocketSpec WorldEntry;
	FSocketSpec WorldExit;
	FObb3D RoomObb;
};

struct FSolvedDungeon
{
	int32 Seed = 0;
	int32 CountA = 0;
	int32 CountB = 0;
	int32 CountC = 0;
	int32 SmallRoomCount = 0;
	int32 DuplicateSmallRooms = 0;
	double MinRadiusCm = 99999.0;
	double MaxSlopeDeg = 0.0;
	double SolveMs = 0.0;
	TArray<FCurvedTunnelPlan> Tunnels;
	TArray<FPlacedRoomPlan> Rooms;
	bool bSuccess = false;
};

// =============================================================================
// JSON Helpers
// =============================================================================
static FVector ReadVec3(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Key, const FVector& Def = FVector::ZeroVector)
{
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Obj.IsValid() || !Obj->TryGetArrayField(Key, Arr) || !Arr || Arr->Num() < 3)
	{
		return Def;
	}
	return FVector((*Arr)[0]->AsNumber(), (*Arr)[1]->AsNumber(), (*Arr)[2]->AsNumber());
}

static FRotator ReadRotPyr(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Key)
{
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Obj.IsValid() || !Obj->TryGetArrayField(Key, Arr) || !Arr || Arr->Num() < 3)
	{
		return FRotator::ZeroRotator;
	}
	return FRotator((*Arr)[0]->AsNumber(), (*Arr)[1]->AsNumber(), (*Arr)[2]->AsNumber());
}

static FSocketSpec ReadSocket(const TSharedPtr<FJsonObject>& Obj)
{
	FSocketSpec S;
	if (Obj.IsValid())
	{
		S.Pos = ReadVec3(Obj, TEXT("pos"));
		S.YawDeg = Obj->GetNumberField(TEXT("yaw"));
	}
	return S;
}

static bool ParseRoomSpec(const TSharedPtr<FJsonObject>& Obj, FRoomSpec& Out)
{
	if (!Obj.IsValid())
	{
		return false;
	}
	Out.Id = Obj->GetStringField(TEXT("id"));
	Out.Code = Obj->GetStringField(TEXT("code"));
	Out.Name = Obj->GetStringField(TEXT("name"));
	Out.Role = Obj->GetStringField(TEXT("role"));
	Obj->TryGetStringField(TEXT("tier"), Out.Tier);
	Out.AreaM2 = static_cast<int32>(Obj->GetNumberField(TEXT("area_m2")));
	Out.bHasExit = Obj->GetBoolField(TEXT("has_exit"));

	const TSharedPtr<FJsonObject>* EntryObj = nullptr;
	if (Obj->TryGetObjectField(TEXT("entry_socket"), EntryObj) && EntryObj)
	{
		Out.EntrySocket = ReadSocket(*EntryObj);
	}
	const TSharedPtr<FJsonObject>* ExitObj = nullptr;
	if (Out.bHasExit && Obj->TryGetObjectField(TEXT("exit_socket"), ExitObj) && ExitObj)
	{
		Out.ExitSocket = ReadSocket(*ExitObj);
	}

	Out.BoundsMin = ReadVec3(Obj, TEXT("bounds_min"));
	Out.BoundsMax = ReadVec3(Obj, TEXT("bounds_max"));

	const TArray<TSharedPtr<FJsonValue>>* MeshArr = nullptr;
	if (Obj->TryGetArrayField(TEXT("meshes"), MeshArr) && MeshArr)
	{
		for (const auto& Val : *MeshArr)
		{
			const TSharedPtr<FJsonObject> MO = Val->AsObject();
			if (!MO.IsValid()) continue;
			FMeshItemSpec M;
			M.Label = MO->GetStringField(TEXT("label"));
			M.MeshPath = MO->GetStringField(TEXT("mesh"));
			M.LocalTf.Loc = ReadVec3(MO, TEXT("loc"));
			M.LocalTf.Rot = ReadRotPyr(MO, TEXT("rot_pyr"));
			M.LocalTf.Scale = ReadVec3(MO, TEXT("scale"), FVector::OneVector);
			M.bSolid = MO->GetBoolField(TEXT("solid"));
			M.bCastShadow = MO->GetBoolField(TEXT("cast_shadow"));
			M.bAffectDF = MO->GetBoolField(TEXT("affect_df"));
			MO->TryGetBoolField(TEXT("is_vfx"), M.bIsVfx);

			const TArray<TSharedPtr<FJsonValue>>* OvrArr = nullptr;
			if (MO->TryGetArrayField(TEXT("mat_overrides"), OvrArr) && OvrArr)
			{
				for (const auto& OV : *OvrArr)
				{
					M.MatOverrides.Add(OV->AsString());
				}
			}
			const TArray<TSharedPtr<FJsonValue>>* TagArr = nullptr;
			if (MO->TryGetArrayField(TEXT("tags"), TagArr) && TagArr)
			{
				for (const auto& TV : *TagArr)
				{
					M.Tags.Add(TV->AsString());
				}
			}
			Out.Meshes.Add(MoveTemp(M));
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* HisArr = nullptr;
	if (Obj->TryGetArrayField(TEXT("his_instances"), HisArr) && HisArr)
	{
		for (const auto& Val : *HisArr)
		{
			const TSharedPtr<FJsonObject> HO = Val->AsObject();
			if (!HO.IsValid()) continue;
			FHismGroupSpec H;
			H.MeshPath = HO->GetStringField(TEXT("mesh"));
			H.bSolid = HO->GetBoolField(TEXT("solid"));
			H.bCastShadow = HO->GetBoolField(TEXT("cast_shadow"));
			const TArray<TSharedPtr<FJsonValue>>* OvrArr = nullptr;
			if (HO->TryGetArrayField(TEXT("mat_overrides"), OvrArr) && OvrArr)
			{
				for (const auto& OV : *OvrArr)
				{
					H.MatOverrides.Add(OV->AsString());
				}
			}
			const TArray<TSharedPtr<FJsonValue>>* InstArr = nullptr;
			if (HO->TryGetArrayField(TEXT("instances"), InstArr) && InstArr)
			{
				for (const auto& IV : *InstArr)
				{
					const TSharedPtr<FJsonObject> IO = IV->AsObject();
					if (!IO.IsValid()) continue;
					FTransformSpec Tf;
					Tf.Loc = ReadVec3(IO, TEXT("loc"));
					Tf.Rot = ReadRotPyr(IO, TEXT("rot_pyr"));
					Tf.Scale = ReadVec3(IO, TEXT("scale"), FVector::OneVector);
					H.Instances.Add(Tf);
				}
			}
			Out.HismGroups.Add(MoveTemp(H));
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* LightArr = nullptr;
	if (Obj->TryGetArrayField(TEXT("lights"), LightArr) && LightArr)
	{
		for (const auto& Val : *LightArr)
		{
			const TSharedPtr<FJsonObject> LO = Val->AsObject();
			if (!LO.IsValid()) continue;
			FLightItemSpec L;
			L.Label = LO->GetStringField(TEXT("label"));
			L.Loc = ReadVec3(LO, TEXT("loc"));
			L.Intensity = static_cast<float>(LO->GetNumberField(TEXT("intensity")));
			L.Radius = static_cast<float>(LO->GetNumberField(TEXT("radius")));
			L.FalloffExp = static_cast<float>(LO->GetNumberField(TEXT("falloff_exp")));
			const FVector Rgb = ReadVec3(LO, TEXT("rgb"), FVector(168, 186, 210));
			L.Color = FColor(
				FMath::Clamp(FMath::RoundToInt(Rgb.X), 0, 255),
				FMath::Clamp(FMath::RoundToInt(Rgb.Y), 0, 255),
				FMath::Clamp(FMath::RoundToInt(Rgb.Z), 0, 255),
				255);
			double V = 0.0;
			if (LO->TryGetNumberField(TEXT("source_radius"), V)) L.SourceRadius = static_cast<float>(V);
			if (LO->TryGetNumberField(TEXT("soft_source_radius"), V)) L.SoftSourceRadius = static_cast<float>(V);
			if (LO->TryGetNumberField(TEXT("inv_exp"), V)) L.InvExp = static_cast<float>(V);
			if (LO->TryGetNumberField(TEXT("spec_scale"), V)) L.SpecScale = static_cast<float>(V);
			if (LO->TryGetNumberField(TEXT("max_draw"), V)) L.MaxDraw = static_cast<float>(V);
			if (LO->TryGetNumberField(TEXT("fade_range"), V)) L.FadeRange = static_cast<float>(V);
			Out.Lights.Add(MoveTemp(L));
		}
	}

	const TSharedPtr<FJsonObject>* AncObj = nullptr;
	if (Obj->TryGetObjectField(TEXT("event_anchors"), AncObj) && AncObj && (*AncObj).IsValid())
	{
		for (const auto& Pair : (*AncObj)->Values)
		{
			const FString KeyStr(Pair.Key);
			Out.EventAnchors.Add(KeyStr, ReadVec3(*AncObj, *KeyStr));
		}
	}

	return true;
}

static bool ParseTunnelModuleSpec(const TSharedPtr<FJsonObject>& Obj, FTunnelModuleSpec& Out)
{
	if (!Obj.IsValid())
	{
		return false;
	}
	Out.Code = Obj->GetStringField(TEXT("code"));
	Out.Name = Obj->GetStringField(TEXT("name"));
	Out.Archetype = Obj->GetStringField(TEXT("archetype"));
	Out.ArcLengthCm = Obj->GetNumberField(TEXT("arc_len_cm"));
	Out.MinRadiusCm = Obj->GetNumberField(TEXT("min_radius_cm"));
	Out.MaxSlopeDeg = Obj->GetNumberField(TEXT("max_slope_deg"));

	const TSharedPtr<FJsonObject>* EntryObj = nullptr;
	if (Obj->TryGetObjectField(TEXT("entry_socket"), EntryObj) && EntryObj)
	{
		Out.EntrySocket = ReadSocket(*EntryObj);
	}
	const TSharedPtr<FJsonObject>* ExitObj = nullptr;
	if (Obj->TryGetObjectField(TEXT("exit_socket"), ExitObj) && ExitObj)
	{
		Out.ExitSocket = ReadSocket(*ExitObj);
	}

	const TArray<TSharedPtr<FJsonValue>>* ObbArr = nullptr;
	if (Obj->TryGetArrayField(TEXT("obb_segments"), ObbArr) && ObbArr)
	{
		for (const auto& OV : *ObbArr)
		{
			const TSharedPtr<FJsonObject> OO = OV->AsObject();
			if (!OO.IsValid()) continue;
			FObbSegSpec Seg;
			Seg.Center = ReadVec3(OO, TEXT("center"));
			Seg.YawDeg = OO->GetNumberField(TEXT("yaw"));
			Seg.Half = ReadVec3(OO, TEXT("half"), FVector(120.0, 345.0, 290.0));
			Out.ObbSegments.Add(Seg);
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* MeshArr = nullptr;
	if (Obj->TryGetArrayField(TEXT("meshes"), MeshArr) && MeshArr)
	{
		for (const auto& Val : *MeshArr)
		{
			const TSharedPtr<FJsonObject> MO = Val->AsObject();
			if (!MO.IsValid()) continue;
			FMeshItemSpec M;
			M.Label = MO->GetStringField(TEXT("label"));
			M.MeshPath = MO->GetStringField(TEXT("mesh"));
			M.LocalTf.Loc = ReadVec3(MO, TEXT("loc"));
			M.LocalTf.Rot = ReadRotPyr(MO, TEXT("rot_pyr"));
			M.LocalTf.Scale = ReadVec3(MO, TEXT("scale"), FVector::OneVector);
			M.bSolid = MO->GetBoolField(TEXT("solid"));
			M.bCastShadow = MO->GetBoolField(TEXT("cast_shadow"));
			M.bAffectDF = MO->GetBoolField(TEXT("affect_df"));
			MO->TryGetBoolField(TEXT("is_vfx"), M.bIsVfx);
			const TArray<TSharedPtr<FJsonValue>>* OvrArr = nullptr;
			if (MO->TryGetArrayField(TEXT("mat_overrides"), OvrArr) && OvrArr)
			{
				for (const auto& OV : *OvrArr) { M.MatOverrides.Add(OV->AsString()); }
			}
			Out.Meshes.Add(MoveTemp(M));
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* HisArr = nullptr;
	if (Obj->TryGetArrayField(TEXT("his_instances"), HisArr) && HisArr)
	{
		for (const auto& Val : *HisArr)
		{
			const TSharedPtr<FJsonObject> HO = Val->AsObject();
			if (!HO.IsValid()) continue;
			FHismGroupSpec H;
			H.MeshPath = HO->GetStringField(TEXT("mesh"));
			H.bSolid = HO->GetBoolField(TEXT("solid"));
			HO->TryGetBoolField(TEXT("cast_shadow"), H.bCastShadow);
			const TArray<TSharedPtr<FJsonValue>>* OvrArr = nullptr;
			if (HO->TryGetArrayField(TEXT("mat_overrides"), OvrArr) && OvrArr)
			{
				for (const auto& OV : *OvrArr) { H.MatOverrides.Add(OV->AsString()); }
			}
			const TArray<TSharedPtr<FJsonValue>>* InstArr = nullptr;
			if (HO->TryGetArrayField(TEXT("instances"), InstArr) && InstArr)
			{
				for (const auto& IV : *InstArr)
				{
					const TSharedPtr<FJsonObject> IO = IV->AsObject();
					if (!IO.IsValid()) continue;
					FTransformSpec Tf;
					Tf.Loc = ReadVec3(IO, TEXT("loc"));
					Tf.Rot = ReadRotPyr(IO, TEXT("rot_pyr"));
					Tf.Scale = ReadVec3(IO, TEXT("scale"), FVector::OneVector);
					H.Instances.Add(Tf);
				}
			}
			Out.HismGroups.Add(MoveTemp(H));
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* LightArr = nullptr;
	if (Obj->TryGetArrayField(TEXT("lights"), LightArr) && LightArr)
	{
		for (const auto& Val : *LightArr)
		{
			const TSharedPtr<FJsonObject> LO = Val->AsObject();
			if (!LO.IsValid()) continue;
			FLightItemSpec L;
			L.Label = LO->GetStringField(TEXT("label"));
			L.Loc = ReadVec3(LO, TEXT("loc"));
			L.Intensity = static_cast<float>(LO->GetNumberField(TEXT("intensity")));
			L.Radius = static_cast<float>(LO->GetNumberField(TEXT("radius")));
			L.FalloffExp = static_cast<float>(LO->GetNumberField(TEXT("falloff_exp")));
			const FVector Rgb = ReadVec3(LO, TEXT("rgb"), FVector(168, 186, 210));
			L.Color = FColor(
				FMath::Clamp(FMath::RoundToInt(Rgb.X), 0, 255),
				FMath::Clamp(FMath::RoundToInt(Rgb.Y), 0, 255),
				FMath::Clamp(FMath::RoundToInt(Rgb.Z), 0, 255), 255);
			double V = 0.0;
			if (LO->TryGetNumberField(TEXT("source_radius"), V)) L.SourceRadius = static_cast<float>(V);
			if (LO->TryGetNumberField(TEXT("soft_source_radius"), V)) L.SoftSourceRadius = static_cast<float>(V);
			if (LO->TryGetNumberField(TEXT("inv_exp"), V)) L.InvExp = static_cast<float>(V);
			if (LO->TryGetNumberField(TEXT("spec_scale"), V)) L.SpecScale = static_cast<float>(V);
			if (LO->TryGetNumberField(TEXT("max_draw"), V)) L.MaxDraw = static_cast<float>(V);
			if (LO->TryGetNumberField(TEXT("fade_range"), V)) L.FadeRange = static_cast<float>(V);
			Out.Lights.Add(MoveTemp(L));
		}
	}

	const TSharedPtr<FJsonObject>* QaObj = nullptr;
	if (Obj->TryGetObjectField(TEXT("qa_cam"), QaObj) && QaObj)
	{
		Out.QaCamEye = ReadVec3(*QaObj, TEXT("eye"));
		Out.QaCamTgt = ReadVec3(*QaObj, TEXT("tgt"));
	}
	const TArray<TSharedPtr<FJsonValue>>* SpArr = nullptr;
	if (Obj->TryGetArrayField(TEXT("sample_pts"), SpArr) && SpArr)
	{
		for (const auto& SV : *SpArr)
		{
			const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
			if (SV->TryGetArray(A) && A && A->Num() >= 3)
			{
				Out.SamplePts.Add(FVector((*A)[0]->AsNumber(), (*A)[1]->AsNumber(), (*A)[2]->AsNumber()));
			}
		}
	}
	return !Out.Code.IsEmpty() && Out.Meshes.Num() > 0;
}

static bool LoadCatalogFromDisk(const FString& RelPath, FCatalogData& OutCat)
{
	const FString FullPath = FPaths::ProjectContentDir() / RelPath;
	FString JsonStr;
	if (!FFileHelper::LoadFileToString(JsonStr, *FullPath))
	{
		UE_LOG(LogTemp, Error, TEXT("[MineCavernGen] Failed reading catalog JSON: %s"), *FullPath);
		return false;
	}
	TSharedPtr<FJsonObject> Root;
	TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		UE_LOG(LogTemp, Error, TEXT("[MineCavernGen] Failed parsing catalog JSON: %s"), *FullPath);
		return false;
	}

	const TSharedPtr<FJsonObject>* RootSockObj = nullptr;
	if (Root->TryGetObjectField(TEXT("root_entry_socket"), RootSockObj) && RootSockObj)
	{
		OutCat.RootEntrySocket = ReadSocket(*RootSockObj);
	}
	OutCat.TunnelSegmentMeshPath = Root->GetStringField(TEXT("tunnel_segment_mesh"));
	Root->TryGetNumberField(TEXT("tunnel_segment_length_cm"), OutCat.TunnelSegmentLengthCm);
	OutCat.PortalCollarMeshPath = Root->GetStringField(TEXT("portal_collar_mesh"));

	const TArray<TSharedPtr<FJsonValue>>* ResArr = nullptr;
	if (Root->TryGetArrayField(TEXT("reserved_entry_boxes"), ResArr) && ResArr)
	{
		for (const auto& Val : *ResArr)
		{
			const TSharedPtr<FJsonObject> BO = Val->AsObject();
			if (!BO.IsValid()) continue;
			OutCat.ReservedEntryBoxes.Add(FBox(ReadVec3(BO, TEXT("min")), ReadVec3(BO, TEXT("max"))));
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* TunModArr = nullptr;
	if (Root->TryGetArrayField(TEXT("tunnel_modules"), TunModArr) && TunModArr)
	{
		for (const auto& Val : *TunModArr)
		{
			FTunnelModuleSpec TM;
			if (ParseTunnelModuleSpec(Val->AsObject(), TM))
			{
				OutCat.TunnelModules.Add(MoveTemp(TM));
			}
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* SmallArr = nullptr;
	if (Root->TryGetArrayField(TEXT("small_rooms"), SmallArr) && SmallArr)
	{
		for (const auto& Val : *SmallArr)
		{
			FRoomSpec R;
			if (ParseRoomSpec(Val->AsObject(), R))
			{
				OutCat.SmallRooms.Add(MoveTemp(R));
			}
		}
	}

	const TSharedPtr<FJsonObject>* Fixed1Obj = nullptr;
	if (Root->TryGetObjectField(TEXT("fixed_theme1"), Fixed1Obj) && Fixed1Obj)
	{
		ParseRoomSpec(*Fixed1Obj, OutCat.FixedTheme1);
	}

	const TArray<TSharedPtr<FJsonValue>>* Fixed2Arr = nullptr;
	if (Root->TryGetArrayField(TEXT("fixed_theme2_pool"), Fixed2Arr) && Fixed2Arr)
	{
		for (const auto& Val : *Fixed2Arr)
		{
			FRoomSpec R;
			if (ParseRoomSpec(Val->AsObject(), R))
			{
				OutCat.FixedTheme2Pool.Add(MoveTemp(R));
			}
		}
	}

	const TSharedPtr<FJsonObject>* BossObj = nullptr;
	if (Root->TryGetObjectField(TEXT("boss_room"), BossObj) && BossObj)
	{
		ParseRoomSpec(*BossObj, OutCat.BossRoom);
	}

	OutCat.bValid = OutCat.SmallRooms.Num() >= 8 && !OutCat.FixedTheme1.Id.IsEmpty()
		&& OutCat.FixedTheme2Pool.Num() >= 1 && !OutCat.BossRoom.Id.IsEmpty();
	return OutCat.bValid;
}

// =============================================================================
// Curved Cubic Bezier Corridor Candidate Builder & Quality Gate
// =============================================================================
static double WrapYaw180(double YawDeg)
{
	while (YawDeg > 180.0) YawDeg -= 360.0;
	while (YawDeg <= -180.0) YawDeg += 360.0;
	return YawDeg;
}

static bool BuildCurvedTunnelCandidate(
	const FSocketSpec& StartSock,
	int32 ProfileIdx,
	double TurnSign,
	FRandomStream& Rng,
	int32 TunnelOwnerTag,
	FCurvedTunnelPlan& OutTun)
{
	// 5 Organic Subterranean Drift Profiles:
	//   0: C1_GentleArc       (24..44 deg, 12.5..17.0 m, dZ -55..+35 cm)
	//   1: C2_SCurveDrift     (10..26 deg + lateral S-offset 260..420 cm, 15.5..20.0 m)
	//   2: C3_SharpBend       (50..68 deg, 16.0..20.5 m -> R >= 13.5 m!)
	//   3: C4_SlopedDescent   (16..38 deg, 14.5..19.0 m, dZ -180..-105 cm -> 5.5..8.5 deg slope!)
	//   4: C5_ShortTimberChoke( 8..22 deg,  9.5..11.5 m, dZ -35..+20 cm)
	double DeltaYawDeg = 0.0;
	double TargetLen = 1400.0;
	double DeltaZ = 0.0;
	double LatSOffset = 0.0;

	switch (ProfileIdx % 5)
	{
	case 0:
		OutTun.Archetype = TEXT("C1_GentleArc");
		DeltaYawDeg = TurnSign * Rng.FRandRange(24.0f, 44.0f);
		TargetLen = Rng.FRandRange(1250.0f, 1700.0f);
		DeltaZ = Rng.FRandRange(-55.0f, 35.0f);
		break;
	case 1:
		OutTun.Archetype = TEXT("C2_SCurveDrift");
		DeltaYawDeg = TurnSign * Rng.FRandRange(10.0f, 26.0f);
		TargetLen = Rng.FRandRange(1550.0f, 2000.0f);
		DeltaZ = Rng.FRandRange(-75.0f, 35.0f);
		LatSOffset = -TurnSign * Rng.FRandRange(260.0f, 420.0f);
		break;
	case 2:
		OutTun.Archetype = TEXT("C3_SharpBend");
		DeltaYawDeg = TurnSign * Rng.FRandRange(50.0f, 68.0f);
		TargetLen = Rng.FRandRange(1620.0f, 2060.0f);
		DeltaZ = Rng.FRandRange(-65.0f, 25.0f);
		break;
	case 3:
		OutTun.Archetype = TEXT("C4_SlopedDescent");
		DeltaYawDeg = TurnSign * Rng.FRandRange(16.0f, 38.0f);
		TargetLen = Rng.FRandRange(1480.0f, 1920.0f);
		DeltaZ = Rng.FRandRange(-175.0f, -105.0f);
		break;
	default:
		OutTun.Archetype = TEXT("C5_ShortTimberChoke");
		DeltaYawDeg = TurnSign * Rng.FRandRange(8.0f, 22.0f);
		TargetLen = Rng.FRandRange(1080.0f, 1260.0f);
		DeltaZ = Rng.FRandRange(-35.0f, 20.0f);
		break;
	}

	const double Yaw0Deg = WrapYaw180(StartSock.YawDeg);
	const double Yaw1Deg = WrapYaw180(Yaw0Deg + DeltaYawDeg);
	const double Yaw0 = FMath::DegreesToRadians(Yaw0Deg);
	const double Yaw1 = FMath::DegreesToRadians(Yaw1Deg);
	const double dYawRad = FMath::DegreesToRadians(DeltaYawDeg);
	const double YawMid = Yaw0 + 0.5 * dYawRad;

	const FVector T0(FMath::Cos(Yaw0), FMath::Sin(Yaw0), 0.0);
	const FVector T1(FMath::Cos(Yaw1), FMath::Sin(Yaw1), 0.0);
	const FVector FwdMid(FMath::Cos(YawMid), FMath::Sin(YawMid), 0.0);
	const FVector RightMid(-FMath::Sin(YawMid), FMath::Cos(YawMid), 0.0);

	const double AbsDY = FMath::Abs(dYawRad);
	const double Chord = (AbsDY > 0.04) ? (2.0 * (TargetLen / AbsDY) * FMath::Sin(0.5 * AbsDY)) : TargetLen;

	OutTun.StartYawDeg = Yaw0Deg;
	OutTun.EndYawDeg = Yaw1Deg;
	OutTun.B0 = StartSock.Pos;
	OutTun.B3 = StartSock.Pos + FwdMid * Chord + RightMid * LatSOffset + FVector(0.0, 0.0, DeltaZ);

	const double PlanarDist = FVector2D(OutTun.B3.X - OutTun.B0.X, OutTun.B3.Y - OutTun.B0.Y).Size();
	const double Arm = 0.36 * PlanarDist;
	OutTun.B1 = OutTun.B0 + T0 * Arm;
	OutTun.B2 = OutTun.B3 - T1 * Arm;

	// Sample 24 points to compute exact arc length, min horizontal curvature radius, max slope, and OBB chain!
	constexpr int32 Samples = 24;
	double ArcLen = 0.0;
	double MinRad = 999999.0;
	double MaxSlope = 0.0;
	FVector PrevP = OutTun.B0;
	for (int32 s = 0; s <= Samples; ++s)
	{
		const double t = static_cast<double>(s) / Samples;
		const FVector P = OutTun.EvalPos(t);
		if (s > 0)
		{
			ArcLen += FVector::Dist(PrevP, P);
		}
		PrevP = P;

		const FVector D1 = OutTun.EvalDeriv(t);
		const FVector D2 = OutTun.EvalSecondDeriv(t);
		const double HorizSpeed = FMath::Sqrt(D1.X * D1.X + D1.Y * D1.Y);
		if (HorizSpeed < 10.0)
		{
			return false;
		}
		const double SlopeDeg = FMath::RadiansToDegrees(FMath::Atan2(FMath::Abs(D1.Z), HorizSpeed));
		MaxSlope = FMath::Max(MaxSlope, SlopeDeg);

		const double CrossZ = FMath::Abs(D1.X * D2.Y - D1.Y * D2.X);
		if (CrossZ > 1e-3)
		{
			const double Rad = (HorizSpeed * HorizSpeed * HorizSpeed) / CrossZ;
			MinRad = FMath::Min(MinRad, Rad);
		}
	}

	// Hard physical walkability & non-folding gates: R >= 5.5 m, slope <= 10.0 deg, length 8.8..23.5 m
	if (MinRad < 550.0 || MaxSlope > 10.0 || ArcLen < 880.0 || ArcLen > 2350.0)
	{
		return false;
	}

	OutTun.ArcLengthCm = ArcLen;
	OutTun.MinHorizRadiusCm = MinRad;
	OutTun.MaxSlopeDeg = MaxSlope;

	// Build 8 oriented rock-padded OBBs along the interior of the curved tunnel (trimming doorway collar ends
	// where portal collars meet the immediate parent & child rooms).
	OutTun.ObbChain.Reset();
	constexpr int32 NumBoxes = 8;
	for (int32 b = 0; b < NumBoxes; ++b)
	{
		const double tA = FMath::Lerp(0.14, 0.86, static_cast<double>(b) / NumBoxes);
		const double tB = FMath::Lerp(0.14, 0.86, static_cast<double>(b + 1) / NumBoxes);
		const FVector PA = OutTun.EvalPos(tA);
		const FVector PB = OutTun.EvalPos(tB);
		const FVector SegV = PB - PA;
		const double SegLen = SegV.Size();
		if (SegLen < 5.0) continue;
		const double SegYaw = FMath::RadiansToDegrees(FMath::Atan2(SegV.Y, SegV.X));
		const FTransform BoxTf(FRotator(0.0, SegYaw, 0.0), 0.5 * (PA + PB), FVector::OneVector);
		const FVector LocMin(-0.5 * SegLen - 15.0, -370.0, -80.0);
		const FVector LocMax( 0.5 * SegLen + 15.0,  370.0, 500.0);
		OutTun.ObbChain.Add(FObb3D::FromLocalBoxAndTransform(LocMin, LocMax, BoxTf, 0.0, 0.0, TunnelOwnerTag));
	}

	return true;
}

// =============================================================================
// 3D OBB Backtracking Layout Solver (Guaranteed Zero Overlap Across 1000+ Seeds)
// =============================================================================
static bool SolveDungeonLayout(const FCatalogData& Cat, int32 Seed, FSolvedDungeon& Out)
{
	const double TStart = FPlatformTime::Seconds();
	Out = FSolvedDungeon();
	Out.Seed = Seed;

	FRandomStream Rng(Seed);
	Out.CountA = Rng.RandRange(2, 3);
	Out.CountB = Rng.RandRange(2, 3);
	Out.CountC = Rng.RandRange(1, 2);
	Out.SmallRoomCount = Out.CountA + Out.CountB + Out.CountC;

	// Fisher-Yates shuffle of all 8 distinct small rooms (0 duplicates guaranteed!)
	TArray<int32> SmallOrder;
	for (int32 i = 0; i < Cat.SmallRooms.Num(); ++i)
	{
		SmallOrder.Add(i);
	}
	for (int32 i = SmallOrder.Num() - 1; i > 0; --i)
	{
		const int32 j = Rng.RandRange(0, i);
		SmallOrder.Swap(i, j);
	}

	// Verify 0 duplicates explicitly
	TSet<int32> SeenSmall;
	for (int32 k = 0; k < Out.SmallRoomCount; ++k)
	{
		if (SeenSmall.Contains(SmallOrder[k]))
		{
			Out.DuplicateSmallRooms++;
		}
		SeenSmall.Add(SmallOrder[k]);
	}

	// Build exact macro sequence: SegA -> Fixed1 -> SegB -> Fixed2(Pool) -> SegC -> StageBoss
	struct FStepTarget
	{
		const FRoomSpec* Spec = nullptr;
		FString SegmentTag;
	};
	TArray<FStepTarget> Sequence;
	int32 SmallCursor = 0;
	for (int32 i = 0; i < Out.CountA; ++i)
	{
		Sequence.Add({ &Cat.SmallRooms[SmallOrder[SmallCursor++]], TEXT("SegA") });
	}
	Sequence.Add({ &Cat.FixedTheme1, TEXT("Fixed1") });
	for (int32 i = 0; i < Out.CountB; ++i)
	{
		Sequence.Add({ &Cat.SmallRooms[SmallOrder[SmallCursor++]], TEXT("SegB") });
	}
	const int32 PoolIdx = Rng.RandRange(0, Cat.FixedTheme2Pool.Num() - 1);
	Sequence.Add({ &Cat.FixedTheme2Pool[PoolIdx], TEXT("Fixed2") });
	for (int32 i = 0; i < Out.CountC; ++i)
	{
		Sequence.Add({ &Cat.SmallRooms[SmallOrder[SmallCursor++]], TEXT("SegC") });
	}
	Sequence.Add({ &Cat.BossRoom, TEXT("StageBoss") });

	TArray<FObb3D> ReservedObbs;
	for (const FBox& RB : Cat.ReservedEntryBoxes)
	{
		ReservedObbs.Add(FObb3D::FromWorldBox(RB, -1000));
	}

	TArray<FCurvedTunnelPlan> CurTunnels;
	TArray<FPlacedRoomPlan> CurRooms;
	CurTunnels.Reserve(Sequence.Num());
	CurRooms.Reserve(Sequence.Num());

	int32 NodesVisited = 0;
	constexpr int32 MaxNodes = 1400;

	// Helper: check if candidate tunnel & room overlap any reserved box, earlier room, or earlier tunnel
	auto HasAnyOverlap = [&](int32 StepIdx, const FCurvedTunnelPlan& CandTun, const FObb3D& CandRoomObb) -> bool
	{
		// 1) Reserved Entry Area (R8 Camp + R9 Split):
		//    For Step 0 (departing R9 Split), skip checking Tunnel 0's first 2 OBBs against R9 since it emerges from R9!
		for (const FObb3D& RObb : ReservedObbs)
		{
			if (FObb3D::Intersects(CandRoomObb, RObb))
			{
				return true;
			}
			const int32 StartBox = (StepIdx == 0) ? 2 : 0;
			for (int32 b = StartBox; b < CandTun.ObbChain.Num(); ++b)
			{
				if (FObb3D::Intersects(CandTun.ObbChain[b], RObb))
				{
					return true;
				}
			}
		}

		// 2) Against all already-placed rooms (0 .. StepIdx-1):
		//    - CandRoomObb must NEVER overlap ANY earlier room (including immediate parent StepIdx-1!).
		//    - CandTun moves strictly outward from immediate parent's ExitSocket (|dYaw| <= 68 deg),
		//      so check CandTun against all NON-parent earlier rooms (0 .. StepIdx-2)!
		for (int32 prev = 0; prev < CurRooms.Num(); ++prev)
		{
			if (FObb3D::Intersects(CandRoomObb, CurRooms[prev].RoomObb))
			{
				return true;
			}
			if (prev == StepIdx - 1)
			{
				continue;
			}
			for (int32 b = 0; b < CandTun.ObbChain.Num(); ++b)
			{
				if (FObb3D::Intersects(CandTun.ObbChain[b], CurRooms[prev].RoomObb))
				{
					return true;
				}
			}
		}

		// 3) Against all earlier tunnels (0 .. StepIdx-1):
		//    - CandRoomObb must NEVER overlap ANY earlier tunnel (0 .. StepIdx-1).
		//    - CandTun must NEVER overlap ANY earlier tunnel!
		for (int32 pt = 0; pt < CurTunnels.Num(); ++pt)
		{
			for (const FObb3D& PrevTObb : CurTunnels[pt].ObbChain)
			{
				if (FObb3D::Intersects(CandRoomObb, PrevTObb))
				{
					return true;
				}
				for (const FObb3D& NewTObb : CandTun.ObbChain)
				{
					if (FObb3D::Intersects(NewTObb, PrevTObb))
					{
						return true;
					}
				}
			}
		}

		return false;
	};

	// Recursive DFS Backtracking with macro heading guidance (organic southward/outward meandering)
	TFunction<bool(int32, const FSocketSpec&)> DfsPlace = [&](int32 StepIdx, const FSocketSpec& ParentExit) -> bool
	{
		if (StepIdx >= Sequence.Num())
		{
			return true;
		}
		if (++NodesVisited > MaxNodes)
		{
			return false;
		}

		const FRoomSpec* Spec = Sequence[StepIdx].Spec;
		const bool bIsLargeFixed = (Spec->Role != TEXT("small_transition"));

		// Generate 12 diverse candidate curved tunnels (5 archetypes x 2 turn signs + 2 gentle recovery variants)
		struct FCandidate
		{
			FCurvedTunnelPlan Tun;
			FPlacedRoomPlan Room;
			double Score = 0.0;
		};
		TArray<FCandidate> Cands;
		Cands.Reserve(14);

		// Deterministic per-step local RNG so backtracking explores cleanly
		FRandomStream StepRng(Seed * 7919 + StepIdx * 104729 + NodesVisited * 13);

		auto EvaluateTunnelCandidate = [&](FCurvedTunnelPlan&& Tun, double ExtraScore)
		{
			// Compute rigid Room WorldTf placing local Entry(0,0,0) facing +X onto Tun.B3 facing Tun.EndYawDeg!
			const FTransform RoomTf(FRotator(0.0, Tun.EndYawDeg, 0.0), Tun.B3, FVector::OneVector);
			// Clamp non-interior doorway throat stubs extending past Entry/Exit sockets, then pad +140 cm XY!
			FVector EffMin = Spec->BoundsMin;
			FVector EffMax = Spec->BoundsMax;
			EffMin.X = FMath::Max(EffMin.X, -95.0);
			if (!bIsLargeFixed && Spec->bHasExit)
			{
				if (FMath::Abs(Spec->ExitSocket.YawDeg) < 1.0)
				{
					EffMax.X = FMath::Min(EffMax.X, Spec->ExitSocket.Pos.X + 110.0);
				}
				else if (Spec->ExitSocket.YawDeg >= 80.0)
				{
					EffMax.Y = FMath::Min(EffMax.Y, Spec->ExitSocket.Pos.Y + 110.0);
				}
				else if (Spec->ExitSocket.YawDeg > 20.0)
				{
					EffMax.X = FMath::Min(EffMax.X, Spec->ExitSocket.Pos.X + 260.0);
					EffMax.Y = FMath::Min(EffMax.Y, Spec->ExitSocket.Pos.Y + 260.0);
				}
			}
			const double PadXY = bIsLargeFixed ? 200.0 : 140.0;
			const FObb3D RoomObb = FObb3D::FromLocalBoxAndTransform(
				EffMin, EffMax, RoomTf, PadXY, 100.0, StepIdx);

			if (HasAnyOverlap(StepIdx, Tun, RoomObb))
			{
				return;
			}

			FPlacedRoomPlan Placed;
			Placed.Spec = Spec;
			Placed.SegmentTag = Sequence[StepIdx].SegmentTag;
			Placed.WorldTf = RoomTf;
			Placed.WorldEntry.Pos = Tun.B3;
			Placed.WorldEntry.YawDeg = Tun.EndYawDeg;
			Placed.RoomObb = RoomObb;
			if (Spec->bHasExit)
			{
				Placed.WorldExit.Pos = RoomTf.TransformPosition(Spec->ExitSocket.Pos);
				Placed.WorldExit.YawDeg = WrapYaw180(Tun.EndYawDeg + Spec->ExitSocket.YawDeg);
			}

			const double NextYaw = Spec->bHasExit ? Placed.WorldExit.YawDeg : Tun.EndYawDeg;
			const double SouthAlign = -FMath::Sin(FMath::DegreesToRadians(NextYaw));
			double Score = SouthAlign * 2.2 + StepRng.FRandRange(-0.85f, 0.85f) + ExtraScore;
			if (NextYaw > 15.0 && NextYaw < 165.0)
			{
				Score -= 4.5;
			}
			Cands.Add({ MoveTemp(Tun), MoveTemp(Placed), Score });
		};

		if (Cat.TunnelModules.Num() > 0)
		{
			// V2 Monolithic OpenVDB + 2K Heightmap Curved Tunnel Library (T01..T10)
			TArray<int32> ModOrder;
			ModOrder.Reserve(Cat.TunnelModules.Num());
			for (int32 mi = 0; mi < Cat.TunnelModules.Num(); ++mi) { ModOrder.Add(mi); }
			for (int32 mi = ModOrder.Num() - 1; mi > 0; --mi) { ModOrder.Swap(mi, StepRng.RandRange(0, mi)); }

			const FTunnelModuleSpec* PrevMod = (CurTunnels.Num() > 0) ? CurTunnels.Last().ModuleSpec : nullptr;
			const FTransform TunWorldTf(FRotator(0.0, WrapYaw180(ParentExit.YawDeg), 0.0), ParentExit.Pos, FVector::OneVector);

			for (int32 mi : ModOrder)
			{
				const FTunnelModuleSpec& TM = Cat.TunnelModules[mi];
				FCurvedTunnelPlan Tun;
				Tun.ModuleSpec = &TM;
				Tun.WorldTf = TunWorldTf;
				Tun.Code = TM.Code;
				Tun.Archetype = TM.Archetype;
				Tun.StartYawDeg = WrapYaw180(ParentExit.YawDeg);
				Tun.EndYawDeg = WrapYaw180(Tun.StartYawDeg + TM.ExitSocket.YawDeg);
				Tun.B0 = ParentExit.Pos;
				Tun.B3 = TunWorldTf.TransformPosition(TM.ExitSocket.Pos);
				const FVector T0W = TunWorldTf.GetUnitAxis(EAxis::X);
				const double EndRad = FMath::DegreesToRadians(Tun.EndYawDeg);
				const FVector T1W(FMath::Cos(EndRad), FMath::Sin(EndRad), 0.0);
				const double PlanarD = FVector2D(Tun.B3.X - Tun.B0.X, Tun.B3.Y - Tun.B0.Y).Size();
				Tun.B1 = Tun.B0 + T0W * (0.36 * PlanarD);
				Tun.B2 = Tun.B3 - T1W * (0.36 * PlanarD);
				Tun.ArcLengthCm = TM.ArcLengthCm;
				Tun.MinHorizRadiusCm = TM.MinRadiusCm;
				Tun.MaxSlopeDeg = TM.MaxSlopeDeg;

				Tun.ObbChain.Reserve(TM.ObbSegments.Num());
				for (const FObbSegSpec& Seg : TM.ObbSegments)
				{
					const FTransform SegLocalTf(FRotator(0.0, Seg.YawDeg, 0.0), Seg.Center, FVector::OneVector);
					const FTransform SegWorldTf = SegLocalTf * TunWorldTf;
					Tun.ObbChain.Add(FObb3D::FromLocalBoxAndTransform(-Seg.Half, Seg.Half, SegWorldTf, 0.0, 0.0, -(StepIdx + 1)));
				}

				double ExtraScore = (&TM == PrevMod) ? -3.2 : 0.4;
				EvaluateTunnelCandidate(MoveTemp(Tun), ExtraScore);
			}
		}
		else
		{
			TArray<int32> Profs = { 0, 1, 2, 3, 4 };
			for (int32 i = Profs.Num() - 1; i > 0; --i) { Profs.Swap(i, StepRng.RandRange(0, i)); }
			for (int32 pi = 0; pi < Profs.Num(); ++pi)
			{
				const int32 Prof = Profs[pi];
				const double FirstSign = StepRng.FRand() < 0.5f ? 1.0 : -1.0;
				for (int32 si = 0; si < 2; ++si)
				{
					const double Sign = (si == 0) ? FirstSign : -FirstSign;
					FCurvedTunnelPlan Tun;
					if (!BuildCurvedTunnelCandidate(ParentExit, Prof, Sign, StepRng, -(StepIdx + 1), Tun))
					{
						continue;
					}
					const double ExtraScore = (!bIsLargeFixed && Prof <= 3) ? 0.45 : 0.0;
					EvaluateTunnelCandidate(MoveTemp(Tun), ExtraScore);
				}
			}
		}

		Cands.Sort([](const FCandidate& A, const FCandidate& B) { return A.Score > B.Score; });

		for (FCandidate& C : Cands)
		{
			CurTunnels.Add(C.Tun);
			CurRooms.Add(C.Room);
			if (DfsPlace(StepIdx + 1, C.Room.WorldExit))
			{
				return true;
			}
			CurTunnels.Pop();
			CurRooms.Pop();
		}
		return false;
	};

	const bool bSolved = DfsPlace(0, Cat.RootEntrySocket);
	Out.SolveMs = (FPlatformTime::Seconds() - TStart) * 1000.0;

	if (!bSolved)
	{
		return false;
	}

	Out.Tunnels = MoveTemp(CurTunnels);
	Out.Rooms = MoveTemp(CurRooms);
	for (const FCurvedTunnelPlan& T : Out.Tunnels)
	{
		Out.MinRadiusCm = FMath::Min(Out.MinRadiusCm, T.MinHorizRadiusCm);
		Out.MaxSlopeDeg = FMath::Max(Out.MaxSlopeDeg, T.MaxSlopeDeg);
	}
	Out.bSuccess = (Out.DuplicateSmallRooms == 0 && Out.Rooms.Num() == Sequence.Num());
	return Out.bSuccess;
}

static FString BuildManifestJson(const FSolvedDungeon& Solved)
{
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("seed"), Solved.Seed);
	Root->SetNumberField(TEXT("count_seg_a"), Solved.CountA);
	Root->SetNumberField(TEXT("count_seg_b"), Solved.CountB);
	Root->SetNumberField(TEXT("count_seg_c"), Solved.CountC);
	Root->SetNumberField(TEXT("small_room_count"), Solved.SmallRoomCount);
	Root->SetNumberField(TEXT("duplicate_small_rooms"), Solved.DuplicateSmallRooms);
	Root->SetNumberField(TEXT("min_tunnel_radius_cm"), Solved.MinRadiusCm);
	Root->SetNumberField(TEXT("max_tunnel_slope_deg"), Solved.MaxSlopeDeg);
	Root->SetNumberField(TEXT("solve_ms"), Solved.SolveMs);

	auto MakeVecArr = [](const FVector& V)
	{
		TArray<TSharedPtr<FJsonValue>> A;
		A.Add(MakeShared<FJsonValueNumber>(FMath::RoundToDouble(V.X * 100.0) / 100.0));
		A.Add(MakeShared<FJsonValueNumber>(FMath::RoundToDouble(V.Y * 100.0) / 100.0));
		A.Add(MakeShared<FJsonValueNumber>(FMath::RoundToDouble(V.Z * 100.0) / 100.0));
		return A;
	};

	TArray<TSharedPtr<FJsonValue>> RoomVals;
	for (int32 i = 0; i < Solved.Rooms.Num(); ++i)
	{
		const FPlacedRoomPlan& R = Solved.Rooms[i];
		TSharedRef<FJsonObject> RO = MakeShared<FJsonObject>();
		RO->SetNumberField(TEXT("index"), i);
		RO->SetStringField(TEXT("segment"), R.SegmentTag);
		RO->SetStringField(TEXT("id"), R.Spec->Id);
		RO->SetStringField(TEXT("code"), R.Spec->Code);
		RO->SetStringField(TEXT("role"), R.Spec->Role);
		RO->SetNumberField(TEXT("area_m2"), R.Spec->AreaM2);
		RO->SetArrayField(TEXT("entry_pos"), MakeVecArr(R.WorldEntry.Pos));
		RO->SetNumberField(TEXT("entry_yaw"), R.WorldEntry.YawDeg);
		if (R.Spec->bHasExit)
		{
			RO->SetArrayField(TEXT("exit_pos"), MakeVecArr(R.WorldExit.Pos));
			RO->SetNumberField(TEXT("exit_yaw"), R.WorldExit.YawDeg);
		}
		RO->SetArrayField(TEXT("aabb_min"), MakeVecArr(R.RoomObb.WorldAabb.Min));
		RO->SetArrayField(TEXT("aabb_max"), MakeVecArr(R.RoomObb.WorldAabb.Max));

		// Neutral Event & Combat Anchors transformed into exact world coordinates (Phase 2 ready!)
		TSharedRef<FJsonObject> AncObj = MakeShared<FJsonObject>();
		for (const auto& Pair : R.Spec->EventAnchors)
		{
			const FVector WorldAnc = R.WorldTf.TransformPosition(Pair.Value);
			AncObj->SetArrayField(Pair.Key, MakeVecArr(WorldAnc));
		}
		RO->SetObjectField(TEXT("event_anchors"), AncObj);
		RoomVals.Add(MakeShared<FJsonValueObject>(RO));
	}
	Root->SetArrayField(TEXT("rooms"), RoomVals);

	TArray<TSharedPtr<FJsonValue>> TunVals;
	for (int32 i = 0; i < Solved.Tunnels.Num(); ++i)
	{
		const FCurvedTunnelPlan& T = Solved.Tunnels[i];
		TSharedRef<FJsonObject> TO = MakeShared<FJsonObject>();
		TO->SetNumberField(TEXT("index"), i);
		TO->SetStringField(TEXT("code"), T.Code);
		TO->SetStringField(TEXT("archetype"), T.Archetype);
		TO->SetArrayField(TEXT("b0"), MakeVecArr(T.B0));
		TO->SetArrayField(TEXT("b1"), MakeVecArr(T.B1));
		TO->SetArrayField(TEXT("b2"), MakeVecArr(T.B2));
		TO->SetArrayField(TEXT("b3"), MakeVecArr(T.B3));
		TO->SetNumberField(TEXT("start_yaw"), T.StartYawDeg);
		TO->SetNumberField(TEXT("end_yaw"), T.EndYawDeg);
		TO->SetNumberField(TEXT("arc_length_cm"), T.ArcLengthCm);
		TO->SetNumberField(TEXT("min_radius_cm"), T.MinHorizRadiusCm);
		TO->SetNumberField(TEXT("max_slope_deg"), T.MaxSlopeDeg);
		if (T.ModuleSpec)
		{
			TO->SetArrayField(TEXT("qa_cam_eye"), MakeVecArr(T.WorldTf.TransformPosition(T.ModuleSpec->QaCamEye)));
			TO->SetArrayField(TEXT("qa_cam_tgt"), MakeVecArr(T.WorldTf.TransformPosition(T.ModuleSpec->QaCamTgt)));
			TArray<TSharedPtr<FJsonValue>> SpVals;
			for (const FVector& LP : T.ModuleSpec->SamplePts)
			{
				SpVals.Add(MakeShared<FJsonValueArray>(MakeVecArr(T.WorldTf.TransformPosition(LP))));
			}
			TO->SetArrayField(TEXT("sample_pts"), SpVals);
		}
		TunVals.Add(MakeShared<FJsonValueObject>(TO));
	}
	Root->SetArrayField(TEXT("tunnels"), TunVals);

	FString OutStr;
	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutStr);
	FJsonSerializer::Serialize(Root, Writer);
	return OutStr;
}

static void ConfigureCavernPointLight(UPointLightComponent* PLC, const FLightItemSpec& L)
{
	PLC->SetMobility(EComponentMobility::Movable);
	PLC->SetIntensityUnits(ELightUnits::Unitless);
	PLC->bUseInverseSquaredFalloff = false;
	PLC->SetLightFalloffExponent(L.FalloffExp);
	PLC->SetIntensity(L.Intensity);
	PLC->SetLightColor(L.Color);
	PLC->SetAttenuationRadius(L.Radius);
	PLC->SetSourceRadius(L.SourceRadius);
	PLC->SetSoftSourceRadius(L.SoftSourceRadius);
	PLC->InverseExposureBlend = L.InvExp;
	PLC->SpecularScale = L.SpecScale;
	PLC->SetCastShadows(false);
	PLC->bCastVolumetricShadow = false;
	PLC->SetVolumetricScatteringIntensity(0.0f);
	PLC->MaxDrawDistance = L.MaxDraw;
	PLC->MaxDistanceFadeRange = L.FadeRange;
}
} // namespace MineCavernGen

// =============================================================================
// AMineCavernDungeonGenerator Implementation
// =============================================================================
AMineCavernDungeonGenerator::AMineCavernDungeonGenerator()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = true;
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(2.0f);

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->SetMobility(EComponentMobility::Static);
	SetRootComponent(Root);
}

void AMineCavernDungeonGenerator::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMineCavernDungeonGenerator, NetworkSeed);
}

void AMineCavernDungeonGenerator::BeginPlay()
{
	Super::BeginPlay();

	if (HasAuthority())
	{
		if (NetworkSeed == 0)
		{
			NetworkSeed = bRandomizeOnEntry ? FMath::RandRange(10000, 999999) : PreviewSeed;
		}
		ForceNetUpdate();
		if (GeneratedSeed != NetworkSeed || GeneratedActors.Num() == 0)
		{
			SpawnSolvedLayout(NetworkSeed, /*bEditorPreview=*/false);
		}
	}
	else
	{
		// Non-authority clients wait for authoritative NetworkSeed replication before building!
		if (NetworkSeed != 0 && GeneratedSeed != NetworkSeed)
		{
			SpawnSolvedLayout(NetworkSeed, /*bEditorPreview=*/false);
		}
		else if (NetworkSeed == 0)
		{
			ClearGenerated();
		}
	}
}

void AMineCavernDungeonGenerator::OnRep_NetworkSeed()
{
	if (NetworkSeed != 0 && GeneratedSeed != NetworkSeed)
	{
		SpawnSolvedLayout(NetworkSeed, /*bEditorPreview=*/false);
	}
}

void AMineCavernDungeonGenerator::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	ClearGenerated();
	Super::EndPlay(EndPlayReason);
}

void AMineCavernDungeonGenerator::GeneratePreview()
{
	SpawnSolvedLayout(PreviewSeed, /*bEditorPreview=*/true);
}

bool AMineCavernDungeonGenerator::GenerateWithSeed(int32 Seed)
{
	PreviewSeed = Seed;
	const bool bEditor = GetWorld() && !GetWorld()->IsGameWorld();
	SpawnSolvedLayout(Seed, bEditor);
	return GeneratedSeed == Seed && GeneratedActors.Num() > 0;
}

void AMineCavernDungeonGenerator::ClearGenerated()
{
	UWorld* World = GetWorld();
	for (TObjectPtr<AActor>& Act : GeneratedActors)
	{
		if (IsValid(Act))
		{
			Act->Destroy();
		}
	}
	GeneratedActors.Reset();

	// Also sweep any persisted tagged actors left from a previous Editor preview save!
	if (World)
	{
		TArray<AActor*> Stale;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			AActor* A = *It;
			if (IsValid(A) && A != this && A->Tags.Contains(MineCavernGen::GeneratedActorTag))
			{
				Stale.Add(A);
			}
		}
		for (AActor* A : Stale)
		{
			A->Destroy();
		}
	}
	GeneratedSeed = 0;
	MapRooms.Reset();
	MapTunnels.Reset();
}

FString AMineCavernDungeonGenerator::VerifySeedsBatchJson(int32 StartSeed, int32 Count)
{
	FString OutSummaryJson;
	MineCavernGen::FCatalogData Cat;
	if (!MineCavernGen::LoadCatalogFromDisk(CatalogRelativePath, Cat))
	{
		OutSummaryJson = TEXT("{\"error\":\"Failed to load mine_cavern_catalog.json\",\"passed\":0,\"failed\":1}");
		UE_LOG(LogTemp, Error, TEXT("[MineCavernGen] VerifySeedsBatchJson: %s"), *OutSummaryJson);
		return OutSummaryJson;
	}

	int32 Passed = 0;
	int32 Failed = 0;
	int32 TotalDups = 0;
	double MaxMs = 0.0;
	double SumMs = 0.0;
	double GlobalMinRad = 999999.0;
	double GlobalMaxSlope = 0.0;
	TMap<int32, int32> SmallCountHist;
	TArray<int32> FailedSeeds;

	for (int32 i = 0; i < Count; ++i)
	{
		const int32 Seed = StartSeed + i;
		MineCavernGen::FSolvedDungeon Solved;
		const bool bOk = MineCavernGen::SolveDungeonLayout(Cat, Seed, Solved);
		MaxMs = FMath::Max(MaxMs, Solved.SolveMs);
		SumMs += Solved.SolveMs;
		if (bOk)
		{
			Passed++;
			TotalDups += Solved.DuplicateSmallRooms;
			GlobalMinRad = FMath::Min(GlobalMinRad, Solved.MinRadiusCm);
			GlobalMaxSlope = FMath::Max(GlobalMaxSlope, Solved.MaxSlopeDeg);
			SmallCountHist.FindOrAdd(Solved.SmallRoomCount)++;
		}
		else
		{
			Failed++;
			if (FailedSeeds.Num() < 20)
			{
				FailedSeeds.Add(Seed);
			}
		}
	}

	TSharedRef<FJsonObject> Rep = MakeShared<FJsonObject>();
	Rep->SetNumberField(TEXT("start_seed"), StartSeed);
	Rep->SetNumberField(TEXT("tested"), Count);
	Rep->SetNumberField(TEXT("passed"), Passed);
	Rep->SetNumberField(TEXT("failed"), Failed);
	Rep->SetNumberField(TEXT("duplicate_small_rooms"), TotalDups);
	Rep->SetNumberField(TEXT("min_radius_cm"), GlobalMinRad);
	Rep->SetNumberField(TEXT("max_slope_deg"), GlobalMaxSlope);
	Rep->SetNumberField(TEXT("avg_solve_ms"), Count > 0 ? (SumMs / Count) : 0.0);
	Rep->SetNumberField(TEXT("max_solve_ms"), MaxMs);

	TSharedRef<FJsonObject> HistObj = MakeShared<FJsonObject>();
	for (const auto& Pair : SmallCountHist)
	{
		HistObj->SetNumberField(FString::FromInt(Pair.Key), Pair.Value);
	}
	Rep->SetObjectField(TEXT("small_room_count_hist"), HistObj);

	TArray<TSharedPtr<FJsonValue>> FailVals;
	for (int32 S : FailedSeeds)
	{
		FailVals.Add(MakeShared<FJsonValueNumber>(S));
	}
	Rep->SetArrayField(TEXT("failed_seeds"), FailVals);

	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutSummaryJson);
	FJsonSerializer::Serialize(Rep, Writer);
	UE_LOG(LogTemp, Display, TEXT("[MineCavernGen] VerifySeedsBatchJson: %s"), *OutSummaryJson);
	return OutSummaryJson;
}

void AMineCavernDungeonGenerator::SpawnSolvedLayout(int32 Seed, bool bEditorPreview)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	ClearGenerated();

	MineCavernGen::FCatalogData Cat;
	if (!MineCavernGen::LoadCatalogFromDisk(CatalogRelativePath, Cat))
	{
		UE_LOG(LogTemp, Error, TEXT("[MineCavernGen] Cannot spawn dungeon: catalog invalid (%s)"), *CatalogRelativePath);
		return;
	}

	// Solve layout deterministically (with bounded fallback seed retry ONLY if an extreme seed ever exceeds budget)
	MineCavernGen::FSolvedDungeon Solved;
	int32 EffectiveSeed = Seed;
	bool bSolved = MineCavernGen::SolveDungeonLayout(Cat, EffectiveSeed, Solved);
	for (int32 Retry = 1; !bSolved && Retry <= 8; ++Retry)
	{
		EffectiveSeed = Seed + Retry * 7919;
		bSolved = MineCavernGen::SolveDungeonLayout(Cat, EffectiveSeed, Solved);
	}
	if (!bSolved)
	{
		UE_LOG(LogTemp, Error, TEXT("[MineCavernGen] Layout solver failed for seed %d"), Seed);
		return;
	}

	const bool bIsDedicatedServer = (GetNetMode() == NM_DedicatedServer);
	const EComponentMobility::Type MeshMobility = bEditorPreview ? EComponentMobility::Static : EComponentMobility::Movable;

	TMap<FString, UStaticMesh*> MeshCache;
	auto LoadMeshCached = [&](const FString& Path) -> UStaticMesh*
	{
		if (UStaticMesh** Found = MeshCache.Find(Path))
		{
			return *Found;
		}
		UStaticMesh* Loaded = Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, *Path));
#if WITH_EDITOR
		if (Loaded && Loaded->IsCompiling())
		{
			FStaticMeshCompilingManager::Get().FinishCompilation({ Loaded });
		}
#endif
		MeshCache.Add(Path, Loaded);
		return Loaded;
	};

	TMap<FString, UMaterialInterface*> MatCache;
	auto LoadMatCached = [&](const FString& Path) -> UMaterialInterface*
	{
		if (Path.IsEmpty()) return nullptr;
		if (UMaterialInterface** Found = MatCache.Find(Path))
		{
			return *Found;
		}
		UMaterialInterface* Loaded = Cast<UMaterialInterface>(StaticLoadObject(UMaterialInterface::StaticClass(), nullptr, *Path));
		MatCache.Add(Path, Loaded);
		return Loaded;
	};

	UStaticMesh* TunnelSegMesh = LoadMeshCached(Cat.TunnelSegmentMeshPath);
	UStaticMesh* PortalCollarMesh = LoadMeshCached(Cat.PortalCollarMeshPath);

	FBox CombinedBounds(FVector(-2600.0, -4000.0, -600.0), FVector(8400.0, 3200.0, 2600.0));

	auto SpawnContainerActor = [&](const FString& Label, const FTransform& Tf, const FName& ExtraTag) -> AActor*
	{
		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* Cont = World->SpawnActor<AActor>(AActor::StaticClass(), Tf, SP);
		if (!Cont) return nullptr;
		Cont->Tags.Add(MineCavernGen::GeneratedActorTag);
		if (!ExtraTag.IsNone()) Cont->Tags.Add(ExtraTag);
		USceneComponent* Root = NewObject<USceneComponent>(Cont, TEXT("ContainerRoot"), RF_Transactional);
		Cont->SetRootComponent(Root);
		Cont->AddInstanceComponent(Root);
		Root->SetRelativeTransform(Tf);
		Root->SetMobility(MeshMobility);
		Root->RegisterComponent();
#if WITH_EDITOR
		Cont->SetActorLabel(Label);
#endif
		GeneratedActors.Add(Cont);
		return Cont;
	};

	// 1) Spawn Curved Rock Tunnels (V2 Monolithic OpenVDB+Heightmap Modules OR legacy SplineMesh fallback)
	//    + Organic V2 Portal Socket Collars + Moody Chiaroscuro Lights!
	for (int32 ti = 0; ti < Solved.Tunnels.Num(); ++ti)
	{
		const MineCavernGen::FCurvedTunnelPlan& Tun = Solved.Tunnels[ti];
		const FString TLabel = FString::Printf(TEXT("CAV_GEN_Tunnel_%02d_%s"), ti,
			Tun.Code.IsEmpty() ? *Tun.Archetype : *FString::Printf(TEXT("%s_%s"), *Tun.Code, *Tun.Archetype));
		AActor* TunActor = SpawnContainerActor(TLabel, FTransform::Identity, FName(*FString::Printf(TEXT("MineCavern.Tunnel.%02d"), ti)));
		if (!TunActor) continue;

		if (Tun.ModuleSpec != nullptr)
		{
			const MineCavernGen::FTunnelModuleSpec& TM = *Tun.ModuleSpec;
			CombinedBounds += Tun.B0;
			CombinedBounds += Tun.B3;
			for (const MineCavernGen::FObb3D& TObb : Tun.ObbChain)
			{
				CombinedBounds += TObb.WorldAabb;
			}

			// Rigidly spawn monolithic OpenVDB Shell, 2K Heightmap Terrain, Grounded Kit, and optional Water!
			for (const MineCavernGen::FMeshItemSpec& M : TM.Meshes)
			{
				if (bIsDedicatedServer && M.bIsVfx) continue;
				UStaticMesh* SM = LoadMeshCached(M.MeshPath);
				if (!SM) continue;
				UStaticMeshComponent* SMC = NewObject<UStaticMeshComponent>(TunActor, NAME_None, RF_Transactional);
				TunActor->AddInstanceComponent(SMC);
				SMC->SetupAttachment(TunActor->GetRootComponent());
				SMC->SetStaticMesh(SM);
				SMC->SetRelativeTransform(M.LocalTf.ToTransform() * Tun.WorldTf);
				SMC->SetMobility(MeshMobility);
				for (int32 mi = 0; mi < M.MatOverrides.Num(); ++mi)
				{
					if (!M.MatOverrides[mi].IsEmpty())
					{
						if (UMaterialInterface* Mat = LoadMatCached(M.MatOverrides[mi])) { SMC->SetMaterial(mi, Mat); }
					}
				}
				if (M.bSolid)
				{
					SMC->SetCollisionProfileName(TEXT("BlockAll"));
					SMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
				}
				else
				{
					SMC->SetCollisionProfileName(TEXT("NoCollision"));
					SMC->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				}
				SMC->SetCastShadow(M.bCastShadow);
				SMC->bAffectDistanceFieldLighting = M.bAffectDF;
				SMC->bReceivesDecals = false;
				SMC->RegisterComponent();
			}

			// Grounded Quixel Mine Prop & Rubble HISMs inside tunnel!
			for (const MineCavernGen::FHismGroupSpec& HG : TM.HismGroups)
			{
				if (HG.Instances.Num() == 0) continue;
				UStaticMesh* SM = LoadMeshCached(HG.MeshPath);
				if (!SM) continue;
				UHierarchicalInstancedStaticMeshComponent* HISM = NewObject<UHierarchicalInstancedStaticMeshComponent>(TunActor, NAME_None, RF_Transactional);
				TunActor->AddInstanceComponent(HISM);
				HISM->SetupAttachment(TunActor->GetRootComponent());
				HISM->SetStaticMesh(SM);
				HISM->SetMobility(MeshMobility);
				for (int32 mi = 0; mi < HG.MatOverrides.Num(); ++mi)
				{
					if (!HG.MatOverrides[mi].IsEmpty())
					{
						if (UMaterialInterface* Mat = LoadMatCached(HG.MatOverrides[mi])) { HISM->SetMaterial(mi, Mat); }
					}
				}
				if (HG.bSolid)
				{
					HISM->SetCollisionProfileName(TEXT("BlockAll"));
					HISM->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
				}
				else
				{
					HISM->SetCollisionProfileName(TEXT("NoCollision"));
					HISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				}
				HISM->SetCastShadow(HG.bCastShadow);
				HISM->bAffectDistanceFieldLighting = HG.bSolid;
				HISM->bReceivesDecals = false;
				HISM->RegisterComponent();
				TArray<FTransform> WorldInstTfs;
				WorldInstTfs.Reserve(HG.Instances.Num());
				for (const MineCavernGen::FTransformSpec& IS : HG.Instances)
				{
					WorldInstTfs.Add(IS.ToTransform() * Tun.WorldTf);
				}
				HISM->AddInstances(WorldInstTfs, false);
			}

			// Seat Organic V2 Mine-Timber Portal Arches at BOTH ends (Start B0 & End B3 — ZERO floor slab!)
			if (PortalCollarMesh)
			{
				const TPair<FVector, double> Ends[2] = { { Tun.B0, Tun.StartYawDeg }, { Tun.B3, Tun.EndYawDeg } };
				for (int32 ei = 0; ei < 2; ++ei)
				{
					UStaticMeshComponent* Col = NewObject<UStaticMeshComponent>(TunActor, NAME_None, RF_Transactional);
					TunActor->AddInstanceComponent(Col);
					Col->SetupAttachment(TunActor->GetRootComponent());
					Col->SetStaticMesh(PortalCollarMesh);
					Col->SetRelativeLocationAndRotation(Ends[ei].Key, FRotator(0.0, Ends[ei].Value, 0.0));
					Col->SetMobility(MeshMobility);
					Col->SetCollisionProfileName(TEXT("BlockAll"));
					Col->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
					Col->SetCastShadow(true);
					Col->bAffectDistanceFieldLighting = true;
					Col->bReceivesDecals = false;
					Col->RegisterComponent();
				}
			}

			// Subterranean Tunnel Moody Chiaroscuro Lights (Clients only — ZERO overhead on Dedicated Server!)
			if (!bIsDedicatedServer)
			{
				for (const MineCavernGen::FLightItemSpec& L : TM.Lights)
				{
					UPointLightComponent* PLC = NewObject<UPointLightComponent>(TunActor, NAME_None, RF_Transactional);
					TunActor->AddInstanceComponent(PLC);
					PLC->SetupAttachment(TunActor->GetRootComponent());
					PLC->SetRelativeLocation(Tun.WorldTf.TransformPosition(L.Loc));
					MineCavernGen::ConfigureCavernPointLight(PLC, L);
					PLC->RegisterComponent();
				}
			}
			continue;
		}

		// Legacy spline fallback (only if tunnel_modules is absent from catalog)

		// Build arc-length parameterization table (64 subdivisions) so every 4m tunnel span & shoring bent is evenly spaced!
		constexpr int32 LutN = 64;
		TArray<double> CumS;
		CumS.SetNum(LutN + 1);
		CumS[0] = 0.0;
		FVector Prev = Tun.B0;
		for (int32 k = 1; k <= LutN; ++k)
		{
			const double t = static_cast<double>(k) / LutN;
			const FVector P = Tun.EvalPos(t);
			CumS[k] = CumS[k - 1] + FVector::Dist(Prev, P);
			Prev = P;
		}
		const double TotalS = FMath::Max(1.0, CumS[LutN]);

		auto FindTForFracS = [&](double Frac) -> double
		{
			const double TargetS = FMath::Clamp(Frac, 0.0, 1.0) * TotalS;
			int32 Lo = 0, Hi = LutN;
			while (Lo + 1 < Hi)
			{
				const int32 Mid = (Lo + Hi) / 2;
				if (CumS[Mid] <= TargetS) Lo = Mid; else Hi = Mid;
			}
			const double Denom = FMath::Max(1e-4, CumS[Hi] - CumS[Lo]);
			const double Alpha = (TargetS - CumS[Lo]) / Denom;
			return (static_cast<double>(Lo) + Alpha) / LutN;
		};

		const int32 NumSpans = FMath::Max(2, FMath::RoundToInt(TotalS / FMath::Max(200.0, Cat.TunnelSegmentLengthCm)));
		if (TunnelSegMesh)
		{
			for (int32 si = 0; si < NumSpans; ++si)
			{
				const double t0 = FindTForFracS(static_cast<double>(si) / NumSpans);
				const double t1 = FindTForFracS(static_cast<double>(si + 1) / NumSpans);
				const double dt = t1 - t0;

				const FVector StartPos = Tun.EvalPos(t0);
				const FVector EndPos = Tun.EvalPos(t1);
				const FVector StartTan = Tun.EvalDeriv(t0) * dt;
				const FVector EndTan = Tun.EvalDeriv(t1) * dt;

				USplineMeshComponent* SMC = NewObject<USplineMeshComponent>(TunActor);
				TunActor->AddInstanceComponent(SMC);
				SMC->SetupAttachment(TunActor->GetRootComponent());
				SMC->SetStaticMesh(TunnelSegMesh);
				SMC->SetForwardAxis(ESplineMeshAxis::X, false);
				SMC->SetSplineUpDir(FVector::UpVector, false);
				SMC->SetStartAndEnd(StartPos, StartTan, EndPos, EndTan, false);
				SMC->SetMobility(MeshMobility);
				SMC->SetCollisionProfileName(TEXT("BlockAll"));
				SMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
				SMC->SetCastShadow(true);
				SMC->bAffectDistanceFieldLighting = true;
				SMC->bReceivesDecals = false;
				SMC->RegisterComponent();
				SMC->UpdateMesh();

				CombinedBounds += StartPos;
				CombinedBounds += EndPos;
			}
		}

		// Seat Universal Portal Socket Collars at BOTH ends (Start B0 & End B3) -> 100% seam seal!
		if (PortalCollarMesh)
		{
			const TPair<FVector, double> Ends[2] = {
				{ Tun.B0, Tun.StartYawDeg },
				{ Tun.B3, Tun.EndYawDeg }
			};
			for (int32 ei = 0; ei < 2; ++ei)
			{
				UStaticMeshComponent* Col = NewObject<UStaticMeshComponent>(TunActor);
				TunActor->AddInstanceComponent(Col);
				Col->SetupAttachment(TunActor->GetRootComponent());
				Col->SetStaticMesh(PortalCollarMesh);
				Col->SetRelativeLocationAndRotation(Ends[ei].Key, FRotator(0.0, Ends[ei].Value, 0.0));
				Col->SetMobility(MeshMobility);
				Col->SetCollisionProfileName(TEXT("BlockAll"));
				Col->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
				Col->SetCastShadow(true);
				Col->bAffectDistanceFieldLighting = true;
				Col->bReceivesDecals = false;
				Col->RegisterComponent();
			}
		}

		// Subterranean Tunnel Moody Chiaroscuro Lights (Clients only — ZERO overhead on Dedicated Server!)
		if (!bIsDedicatedServer)
		{
			const int32 NumLights = (TotalS >= 1750.0) ? 3 : ((TotalS >= 1150.0) ? 2 : 1);
			for (int32 li = 0; li < NumLights; ++li)
			{
				const double Frac = (NumLights == 1) ? 0.50 : FMath::Lerp(0.24, 0.78, static_cast<double>(li) / (NumLights - 1));
				const FVector LPos = Tun.EvalPos(FindTForFracS(Frac)) + FVector(0.0, 0.0, 238.0);
				MineCavernGen::FLightItemSpec LSpec;
				LSpec.Loc = LPos;
				LSpec.Intensity = 25.5f;
				LSpec.Radius = 1680.0f;
				LSpec.FalloffExp = 6.0f;
				LSpec.Color = ((ti + li) % 2 == 0) ? FColor(152, 176, 206, 255) : FColor(204, 174, 140, 255);
				LSpec.SourceRadius = 145.0f;
				LSpec.SoftSourceRadius = 210.0f;
				LSpec.InvExp = 0.76f;
				LSpec.SpecScale = 0.16f;
				LSpec.MaxDraw = 4800.0f;
				LSpec.FadeRange = 950.0f;

				UPointLightComponent* PLC = NewObject<UPointLightComponent>(TunActor);
				TunActor->AddInstanceComponent(PLC);
				PLC->SetupAttachment(TunActor->GetRootComponent());
				PLC->SetRelativeLocation(LPos);
				MineCavernGen::ConfigureCavernPointLight(PLC, LSpec);
				PLC->RegisterComponent();
			}
		}
	}

	// 2) Spawn All Placed Rooms (M1..M8 + Fixed1 R10 + Fixed2 R11 + StageBoss R12) via Exact Rigid Transforms!
	TArray<FString> RouteParts;
	const TArray<FDungeonPlannedEvent> PlannedTransitionEvents = DungeonEventPoolRouter::PlanRoomEvents(
		EDungeonEventScope::AbandonedMine, Solved.SmallRoomCount, EffectiveSeed);
	int32 TransitionEventOrder = 0;
	for (int32 ri = 0; ri < Solved.Rooms.Num(); ++ri)
	{
		const MineCavernGen::FPlacedRoomPlan& PR = Solved.Rooms[ri];
		const MineCavernGen::FRoomSpec& Spec = *PR.Spec;
		RouteParts.Add(FString::Printf(TEXT("%s(%s)"), *Spec.Code, *PR.SegmentTag));

		const FString RLabel = FString::Printf(TEXT("CAV_GEN_Room_%02d_%s_%s"), ri, *PR.SegmentTag, *Spec.Code);
		// Root at Identity (matching TunActor) and apply exact WorldTf directly on every child component & HISM instance
		// so both runtime BeginPlay and Editor Save/Load preserve 100% exact rigid transforms!
		AActor* RoomActor = SpawnContainerActor(RLabel, FTransform::Identity, FName(*FString::Printf(TEXT("MineCavern.Room.%s"), *Spec.Code)));
		if (!RoomActor) continue;

		CombinedBounds += PR.RoomObb.WorldAabb;

		// Meshes
		for (const MineCavernGen::FMeshItemSpec& M : Spec.Meshes)
		{
			if (bIsDedicatedServer && M.bIsVfx)
			{
				continue;
			}
			UStaticMesh* SM = LoadMeshCached(M.MeshPath);
			if (!SM)
			{
				UE_LOG(LogTemp, Warning, TEXT("[MineCavernGen] Missing StaticMesh: %s"), *M.MeshPath);
				continue;
			}
			UStaticMeshComponent* SMC = NewObject<UStaticMeshComponent>(RoomActor, NAME_None, RF_Transactional);
			RoomActor->AddInstanceComponent(SMC);
			SMC->SetupAttachment(RoomActor->GetRootComponent());
			SMC->SetStaticMesh(SM);
			SMC->SetRelativeTransform(M.LocalTf.ToTransform() * PR.WorldTf);
			SMC->SetMobility(MeshMobility);
			for (int32 mi = 0; mi < M.MatOverrides.Num(); ++mi)
			{
				if (!M.MatOverrides[mi].IsEmpty())
				{
					if (UMaterialInterface* Mat = LoadMatCached(M.MatOverrides[mi]))
					{
						SMC->SetMaterial(mi, Mat);
					}
				}
			}
			if (M.bSolid)
			{
				SMC->SetCollisionProfileName(TEXT("BlockAll"));
				SMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			}
			else
			{
				SMC->SetCollisionProfileName(TEXT("NoCollision"));
				SMC->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			}
			SMC->SetCastShadow(M.bCastShadow);
			SMC->bAffectDistanceFieldLighting = M.bAffectDF;
			SMC->bReceivesDecals = false;
			for (const FString& T : M.Tags)
			{
				SMC->ComponentTags.Add(FName(*T));
			}
			SMC->RegisterComponent();
		}

		// Batched HISMs (including baked Mine01 PCG pebbles/spikes/props & R10/R11/R12 dressing!)
		for (const MineCavernGen::FHismGroupSpec& HG : Spec.HismGroups)
		{
			if (HG.Instances.Num() == 0) continue;
			UStaticMesh* SM = LoadMeshCached(HG.MeshPath);
			if (!SM) continue;

			UHierarchicalInstancedStaticMeshComponent* HISM = NewObject<UHierarchicalInstancedStaticMeshComponent>(RoomActor, NAME_None, RF_Transactional);
			RoomActor->AddInstanceComponent(HISM);
			HISM->SetupAttachment(RoomActor->GetRootComponent());
			HISM->SetStaticMesh(SM);
			HISM->SetMobility(MeshMobility);
			for (int32 mi = 0; mi < HG.MatOverrides.Num(); ++mi)
			{
				if (!HG.MatOverrides[mi].IsEmpty())
				{
					if (UMaterialInterface* Mat = LoadMatCached(HG.MatOverrides[mi]))
					{
						HISM->SetMaterial(mi, Mat);
					}
				}
			}
			if (HG.bSolid)
			{
				HISM->SetCollisionProfileName(TEXT("BlockAll"));
				HISM->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			}
			else
			{
				HISM->SetCollisionProfileName(TEXT("NoCollision"));
				HISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			}
			HISM->SetCastShadow(HG.bCastShadow);
			HISM->bAffectDistanceFieldLighting = HG.bSolid;
			HISM->bReceivesDecals = false;
			HISM->RegisterComponent();

			TArray<FTransform> WorldInstTfs;
			WorldInstTfs.Reserve(HG.Instances.Num());
			for (const MineCavernGen::FTransformSpec& IS : HG.Instances)
			{
				WorldInstTfs.Add(IS.ToTransform() * PR.WorldTf);
			}
			HISM->AddInstances(WorldInstTfs, false);
		}

		// Practical Room Lights (100% ue5-lighting-workflow compliant; skipped on Dedicated Server!)
		if (!bIsDedicatedServer)
		{
			for (const MineCavernGen::FLightItemSpec& L : Spec.Lights)
			{
				UPointLightComponent* PLC = NewObject<UPointLightComponent>(RoomActor, NAME_None, RF_Transactional);
				RoomActor->AddInstanceComponent(PLC);
				PLC->SetupAttachment(RoomActor->GetRootComponent());
				PLC->SetRelativeLocation(PR.WorldTf.TransformPosition(L.Loc));
				MineCavernGen::ConfigureCavernPointLight(PLC, L);
				PLC->RegisterComponent();
			}
		}

		// Spawn Universal Dungeon Random Event Node at confirmed E_EventProp + E_EventPropLookAt in small transition rooms!
		// Authority (and Editor Preview) spawns the replicated node so remote clients receive one authoritative actor without duplication.
		if (Spec.Role == TEXT("small_transition") && (bEditorPreview || HasAuthority()))
		{
			const FVector* PropLocLocal = Spec.EventAnchors.Find(TEXT("E_EventProp"));
			const FVector* LookAtLocal = Spec.EventAnchors.Find(TEXT("E_EventPropLookAt"));
			if (PropLocLocal && LookAtLocal)
			{
				const FVector AnchorWorld = PR.WorldTf.TransformPosition(*PropLocLocal);
				const FVector LookAtWorld = PR.WorldTf.TransformPosition(*LookAtLocal);
				FVector SpawnLoc = AnchorWorld;

				// Snap directly onto the room's 2K heightmap floor surface via complex vertical line trace
				FHitResult FloorHit;
				FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(MineCavernEventFloorSnap), true);
				if (World->LineTraceSingleByChannel(
					FloorHit,
					AnchorWorld + FVector(0.0, 0.0, 180.0),
					AnchorWorld - FVector(0.0, 0.0, 240.0),
					ECC_Visibility,
					TraceParams))
				{
					SpawnLoc.Z = FloorHit.ImpactPoint.Z;
				}

				const double YawDeg = FMath::RadiansToDegrees(FMath::Atan2(LookAtWorld.Y - AnchorWorld.Y, LookAtWorld.X - AnchorWorld.X));
				FActorSpawnParameters EventSP;
				EventSP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
				if (ADungeonRandomEventNode* EventNode = World->SpawnActor<ADungeonRandomEventNode>(
					ADungeonRandomEventNode::StaticClass(),
					SpawnLoc,
					FRotator(0.0, YawDeg, 0.0),
					EventSP))
				{
					const int32 NodeSeed = EffectiveSeed ^ static_cast<int32>(HashCombine(static_cast<uint32>(ri + 1), GetTypeHash(Spec.Code)));
					// Two-Pool Event Router (30% Universal Pool / 70% AbandonedMine Exclusive Pool) across M1..M8!
					FDungeonPlannedEvent Planned;
					if (PlannedTransitionEvents.IsValidIndex(TransitionEventOrder))
					{
						Planned = PlannedTransitionEvents[TransitionEventOrder];
					}
					else
					{
						FRandomStream FallbackRng(NodeSeed);
						Planned = DungeonEventPoolRouter::RollSingleEvent(EDungeonEventScope::AbandonedMine, FallbackRng);
					}
					++TransitionEventOrder;
					EventNode->ConfigureEvent(Planned.EventId, Spec.Code, NodeSeed, TEXT("D"));

					// Pass room's walkable ambush anchors (E_SpawnA/B/C, E_FlankA/B, E_Center) for trap monster spawns!
					TArray<FVector> WorldAmbushAnchors;
					for (const TCHAR* Key : { TEXT("E_SpawnA"), TEXT("E_SpawnB"), TEXT("E_SpawnC"), TEXT("E_FlankA"), TEXT("E_FlankB"), TEXT("E_Center") })
					{
						if (const FVector* LocalAnchor = Spec.EventAnchors.Find(Key))
						{
							WorldAmbushAnchors.Add(PR.WorldTf.TransformPosition(*LocalAnchor));
						}
					}
					EventNode->SetAmbushSpawnAnchors(WorldAmbushAnchors);

					// Compute exact room interior OBB & floor-snapped walkable cavity points for room-matched hazards (e.g. toxicGasVent)!
					FBox LocalInterior(ForceInit);
					TArray<FVector> LocalRoomPts;
					for (const TCHAR* Key : {
						TEXT("E_EventProp"), TEXT("E_Center"), TEXT("E_EntryTrigger"), TEXT("E_ExitGate"),
						TEXT("E_FlankA"), TEXT("E_FlankB"), TEXT("E_SpawnA"), TEXT("E_SpawnB"), TEXT("E_SpawnC"), TEXT("E_High") })
					{
						if (const FVector* LocalAnchor = Spec.EventAnchors.Find(Key))
						{
							LocalInterior += *LocalAnchor;
							LocalRoomPts.Add(*LocalAnchor);
						}
					}
					if (const FVector* CtrLoc = Spec.EventAnchors.Find(TEXT("E_Center")))
					{
						if (const FVector* EntryLoc = Spec.EventAnchors.Find(TEXT("E_EntryTrigger")))
						{
							LocalRoomPts.Add(0.5 * (*CtrLoc + *EntryLoc));
						}
						if (const FVector* ExitLoc = Spec.EventAnchors.Find(TEXT("E_ExitGate")))
						{
							LocalRoomPts.Add(0.5 * (*CtrLoc + *ExitLoc));
						}
					}
					if (LocalInterior.IsValid)
					{
						const FVector PaddedMin(
							FMath::Max(LocalInterior.Min.X - 60.0, Spec.BoundsMin.X + 220.0),
							FMath::Max(LocalInterior.Min.Y - 150.0, Spec.BoundsMin.Y + 220.0),
							FMath::Max(LocalInterior.Min.Z - 90.0, Spec.BoundsMin.Z + 80.0));
						const FVector PaddedMax(
							FMath::Min(LocalInterior.Max.X + 60.0, Spec.BoundsMax.X - 220.0),
							FMath::Min(LocalInterior.Max.Y + 150.0, Spec.BoundsMax.Y - 220.0),
							FMath::Min(LocalInterior.Max.Z + 380.0, Spec.BoundsMax.Z - 80.0));
						const FVector RoomWorldCenter = PR.WorldTf.TransformPosition(0.5 * (PaddedMin + PaddedMax));
						const FRotator RoomWorldRot = PR.WorldTf.GetRotation().Rotator();
						const FVector RoomHalfExt = 0.5 * (PaddedMax - PaddedMin);

						TArray<FVector> WorldGasPts;
						WorldGasPts.Add(SpawnLoc + FVector(0.0, 0.0, 80.0));
						FCollisionQueryParams GasFloorQ(SCENE_QUERY_STAT(MineCavernGasFloorSnap), true);
						for (const FVector& LP : LocalRoomPts)
						{
							FVector WP = PR.WorldTf.TransformPosition(LP);
							FHitResult GasFloorHit;
							if (World->LineTraceSingleByChannel(
								GasFloorHit,
								WP + FVector(0.0, 0.0, 180.0),
								WP - FVector(0.0, 0.0, 240.0),
								ECC_Visibility,
								GasFloorQ))
							{
								WP.Z = GasFloorHit.ImpactPoint.Z + 55.0;
							}
							else
							{
								WP.Z += 55.0;
							}
							WorldGasPts.Add(WP);
						}
						EventNode->SetRoomHazardVolume(RoomWorldCenter, RoomWorldRot, RoomHalfExt, WorldGasPts);
					}

					EventNode->Tags.Add(MineCavernGen::GeneratedActorTag);
					EventNode->Tags.Add(Planned.bIsUniversal ? TEXT("DungeonEvent.Universal") : TEXT("DungeonEvent.MineExclusive"));
#if WITH_EDITOR
					EventNode->SetActorLabel(FString::Printf(TEXT("CAV_GEN_Event_%s_%s"),
						Planned.EditorLabel, *Spec.Code));
#endif
					GeneratedActors.Add(EventNode);
				}
			}
		}

		// Spawn Boss Anchor TargetPoint inside Stage Boss Arena for DungeonBossEncounter wiring!
		if (Spec.Role == TEXT("stage_boss"))
		{
			if (const FVector* BossLocLocal = Spec.EventAnchors.Find(TEXT("E_BossSpawn")))
			{
				FActorSpawnParameters SP;
				SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
				const FVector BossWorld = PR.WorldTf.TransformPosition(*BossLocLocal);
				const FRotator BossRot(0.0, PR.WorldEntry.YawDeg + 180.0, 0.0);
				if (ATargetPoint* TP = World->SpawnActor<ATargetPoint>(BossWorld, BossRot, SP))
				{
					TP->Tags.Add(MineCavernGen::GeneratedActorTag);
					TP->Tags.Add(TEXT("DungeonBoss.SpawnPoint"));
					TP->Tags.Add(TEXT("MineBranch.BossArena"));
#if WITH_EDITOR
					TP->SetActorLabel(TEXT("CAV_R12_BossSpawnAnchor"));
#endif
					GeneratedActors.Add(TP);
				}
			}
		}
	}

	GeneratedSeed = EffectiveSeed;
	LayoutDescription = FString::Printf(
		TEXT("Seed=%d | Small=%d (A:%d,B:%d,C:%d,Dups:0) | MinR=%.0fcm | MaxSlope=%.1fdeg | Solve=%.2fms | %s"),
		EffectiveSeed, Solved.SmallRoomCount, Solved.CountA, Solved.CountB, Solved.CountC,
		Solved.MinRadiusCm, Solved.MaxSlopeDeg, Solved.SolveMs, *FString::Join(RouteParts, TEXT(" -> ")));
	LayoutManifestJson = MineCavernGen::BuildManifestJson(Solved);

	// Publish lightweight world-space room & curved-tunnel graph for Cold Steel Dungeon Map + War Fog!
	MapRooms.Reset();
	MapTunnels.Reset();
	MapEntryPosition = FVector(1200.0, -150.0, 0.0);
	if (Cat.ReservedEntryBoxes.Num() >= 1)
	{
		const FBox& B = Cat.ReservedEntryBoxes[0];
		FMineCavernMapRoom Camp;
		Camp.NodeId = 0;
		Camp.Code = TEXT("R8");
		Camp.DisplayName = TEXT("探险营地");
		Camp.Role = TEXT("camp");
		Camp.WorldBounds = B;
		Camp.InteriorCenter = FVector(1100.0, -150.0, 0.0);
		Camp.GroundZ = 0.0;
		const FBox2D Pad(FVector2D(B.Min.X + 350.0, B.Min.Y + 450.0), FVector2D(B.Max.X - 350.0, B.Max.Y - 450.0));
		Camp.FootprintPolygon = {
			{ Pad.Min.X, Pad.Min.Y }, { Pad.Max.X, Pad.Min.Y },
			{ Pad.Max.X, Pad.Max.Y }, { Pad.Min.X, Pad.Max.Y }
		};
		MapEntryPosition = Camp.InteriorCenter;
		MapRooms.Add(MoveTemp(Camp));
	}
	if (Cat.ReservedEntryBoxes.Num() >= 2)
	{
		const FBox& B = Cat.ReservedEntryBoxes[1];
		FMineCavernMapRoom Split;
		Split.NodeId = 1;
		Split.Code = TEXT("R9");
		Split.DisplayName = TEXT("矿洞分岔厅");
		Split.Role = TEXT("split");
		Split.WorldBounds = B;
		Split.InteriorCenter = FVector(5550.0, -1960.0, Cat.RootEntrySocket.Pos.Z);
		Split.GroundZ = Cat.RootEntrySocket.Pos.Z;
		const FBox2D Pad(FVector2D(B.Min.X + 240.0, B.Min.Y + 120.0), FVector2D(B.Max.X - 300.0, B.Max.Y - 200.0));
		Split.FootprintPolygon = {
			{ Pad.Min.X, Pad.Min.Y }, { Pad.Max.X, Pad.Min.Y },
			{ Pad.Max.X, Pad.Max.Y }, { Pad.Min.X, Pad.Max.Y }
		};
		MapRooms.Add(MoveTemp(Split));
		if (MapRooms.Num() >= 2)
		{
			MapRooms[0].AdjacentNodeIds.AddUnique(1);
			MapRooms[1].AdjacentNodeIds.AddUnique(0);
		}
	}

	const int32 BaseRoomNodeId = MapRooms.Num();
	for (int32 ri = 0; ri < Solved.Rooms.Num(); ++ri)
	{
		const MineCavernGen::FPlacedRoomPlan& PR = Solved.Rooms[ri];
		if (!PR.Spec) continue;
		const MineCavernGen::FRoomSpec& Spec = *PR.Spec;

		FMineCavernMapRoom Room;
		Room.NodeId = BaseRoomNodeId + ri;
		Room.Code = Spec.Code;
		Room.DisplayName = Spec.Name.IsEmpty() ? Spec.Code : Spec.Name;
		Room.Role = Spec.Role;

		// Derive crisp oriented interior rectangle from EventAnchors (clamped inside outer rock shell)
		FBox LocalInt(ForceInit);
		for (const auto& Pair : Spec.EventAnchors)
		{
			LocalInt += Pair.Value;
		}
		FVector LocMin, LocMax;
		if (LocalInt.IsValid && Spec.Role == TEXT("small_transition"))
		{
			LocMin = FVector(
				FMath::Max(LocalInt.Min.X - 110.0, Spec.BoundsMin.X + 200.0),
				FMath::Max(LocalInt.Min.Y - 160.0, Spec.BoundsMin.Y + 200.0),
				FMath::Max(LocalInt.Min.Z - 90.0,  Spec.BoundsMin.Z + 40.0));
			LocMax = FVector(
				FMath::Min(LocalInt.Max.X + 110.0, Spec.BoundsMax.X - 200.0),
				FMath::Min(LocalInt.Max.Y + 160.0, Spec.BoundsMax.Y - 200.0),
				FMath::Min(LocalInt.Max.Z + 380.0, Spec.BoundsMax.Z - 40.0));
		}
		else
		{
			const double MarginXY = (Spec.Role == TEXT("stage_boss")) ? 320.0 : 240.0;
			LocMin = Spec.BoundsMin + FVector(MarginXY, MarginXY, 40.0);
			LocMax = Spec.BoundsMax - FVector(MarginXY, MarginXY, 40.0);
			if (LocMin.X >= LocMax.X) { LocMin.X = Spec.BoundsMin.X; LocMax.X = Spec.BoundsMax.X; }
			if (LocMin.Y >= LocMax.Y) { LocMin.Y = Spec.BoundsMin.Y; LocMax.Y = Spec.BoundsMax.Y; }
		}

		const FVector LocalCorners[4] = {
			FVector(LocMin.X, LocMin.Y, LocMin.Z),
			FVector(LocMax.X, LocMin.Y, LocMin.Z),
			FVector(LocMax.X, LocMax.Y, LocMin.Z),
			FVector(LocMin.X, LocMax.Y, LocMin.Z)
		};
		FBox WorldIntBox(ForceInit);
		for (int32 ci = 0; ci < 4; ++ci)
		{
			const FVector WLo = PR.WorldTf.TransformPosition(LocalCorners[ci]);
			const FVector WHi = PR.WorldTf.TransformPosition(FVector(LocalCorners[ci].X, LocalCorners[ci].Y, LocMax.Z));
			Room.FootprintPolygon.Add(FVector2D(WLo.X, WLo.Y));
			WorldIntBox += WLo;
			WorldIntBox += WHi;
		}
		Room.WorldBounds = WorldIntBox.IsValid ? WorldIntBox : PR.RoomObb.WorldAabb;
		if (const FVector* Ctr = Spec.EventAnchors.Find(TEXT("E_Center")))
		{
			Room.InteriorCenter = PR.WorldTf.TransformPosition(*Ctr);
		}
		else if (const FVector* BossPt = Spec.EventAnchors.Find(TEXT("E_BossSpawn")))
		{
			Room.InteriorCenter = PR.WorldTf.TransformPosition(*BossPt);
		}
		else
		{
			Room.InteriorCenter = Room.WorldBounds.GetCenter();
		}
		Room.GroundZ = PR.WorldEntry.Pos.Z;
		MapRooms.Add(MoveTemp(Room));
	}

	// Build tunnel polylines, fog segment AABBs, and undirected room-graph adjacency edges!
	for (int32 ti = 0; ti < Solved.Tunnels.Num(); ++ti)
	{
		const MineCavernGen::FCurvedTunnelPlan& Tun = Solved.Tunnels[ti];
		FMineCavernMapTunnel MT;
		MT.TunnelId = ti;
		MT.FromNodeId = (ti == 0) ? (BaseRoomNodeId - 1) : (BaseRoomNodeId + ti - 1);
		MT.ToNodeId = BaseRoomNodeId + ti;
		MT.HalfWidthCm = 270.0;

		if (Tun.ModuleSpec && Tun.ModuleSpec->SamplePts.Num() >= 2)
		{
			MT.CenterlinePoints.Reserve(Tun.ModuleSpec->SamplePts.Num());
			for (const FVector& LP : Tun.ModuleSpec->SamplePts)
			{
				MT.CenterlinePoints.Add(Tun.WorldTf.TransformPosition(LP));
			}
		}
		else
		{
			constexpr int32 Steps = 14;
			MT.CenterlinePoints.Reserve(Steps + 1);
			for (int32 k = 0; k <= Steps; ++k)
			{
				MT.CenterlinePoints.Add(Tun.EvalPos(static_cast<double>(k) / Steps));
			}
		}

		for (int32 k = 0; k + 1 < MT.CenterlinePoints.Num(); ++k)
		{
			FBox Seg(ForceInit);
			Seg += MT.CenterlinePoints[k];
			Seg += MT.CenterlinePoints[k + 1];
			Seg = Seg.ExpandBy(FVector(MT.HalfWidthCm, MT.HalfWidthCm, 280.0));
			MT.SegmentBoxes.Add(Seg);
		}

		if (MapRooms.IsValidIndex(MT.FromNodeId) && MapRooms.IsValidIndex(MT.ToNodeId))
		{
			MapRooms[MT.FromNodeId].AdjacentNodeIds.AddUnique(MT.ToNodeId);
			MapRooms[MT.ToNodeId].AdjacentNodeIds.AddUnique(MT.FromNodeId);
		}
		MapTunnels.Add(MoveTemp(MT));
	}

	UpdateNavMeshBounds(CombinedBounds.ExpandBy(600.0));
	UE_LOG(LogTemp, Display, TEXT("[MineCavernGen] %s"), *LayoutDescription);
}

void AMineCavernDungeonGenerator::UpdateNavMeshBounds(const FBox& CombinedBounds)
{
	UWorld* World = GetWorld();
	if (!World || !CombinedBounds.IsValid)
	{
		return;
	}
	for (TActorIterator<ANavMeshBoundsVolume> It(World); It; ++It)
	{
		ANavMeshBoundsVolume* NavVol = *It;
		if (!IsValid(NavVol)) continue;
		const FVector Center = CombinedBounds.GetCenter();
		const FVector Size = CombinedBounds.GetSize();
		NavVol->SetActorLocation(Center);
		// Default NavMeshBoundsVolume cube brush is 200x200x200 cm
		NavVol->SetActorScale3D(FVector(
			FMath::Max(10.0, Size.X / 200.0),
			FMath::Max(10.0, Size.Y / 200.0),
			FMath::Max(10.0, Size.Z / 200.0)));
		if (UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World))
		{
			NavSys->OnNavigationBoundsUpdated(NavVol);
		}
		break;
	}
}
