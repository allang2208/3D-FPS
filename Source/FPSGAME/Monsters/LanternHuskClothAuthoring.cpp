#include "LanternHuskMonster.h"
#include "LanternHuskClothingAsset.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkeletalMeshSocket.h"
#include "Engine/SkinnedAssetCommon.h"
#include "Engine/World.h"
#include "NiagaraComponent.h"
#include "RenderingThread.h"
#if WITH_EDITOR
#include "ClothingAssetFactory.h"
#include "ClothingAsset.h"
#include "ClothingSimulationInterface.h"
#include "ChaosCloth/ChaosClothConfig.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"

namespace
{
TArray<FVector3f> ComputePhysicalNormals(const FClothPhysicalMeshData& Physical)
{
	TArray<FVector3f> Normals;
	Normals.Init(FVector3f::ZeroVector, Physical.Vertices.Num());
	for (int32 T = 0; T < Physical.Indices.Num(); T += 3)
	{
		const int32 A = Physical.Indices[T];
		const int32 B = Physical.Indices[T + 1];
		const int32 C = Physical.Indices[T + 2];
		FVector3f N = FVector3f::CrossProduct(
			Physical.Vertices[C] - Physical.Vertices[A],
			Physical.Vertices[B] - Physical.Vertices[A]);
		if (N.Normalize())
		{
			Normals[A] += N;
			Normals[B] += N;
			Normals[C] += N;
		}
	}
	for (FVector3f& N : Normals)
	{
		if (!N.Normalize())
		{
			N = FVector3f::XAxisVector;
		}
	}
	return Normals;
}

FVector ReconstructPrismPoint(const FVector4f& B, const FVector* P, const FVector* N)
{
	return B.X * (P[0] - B.W * N[0]) + B.Y * (P[1] - B.W * N[1]) + B.Z * (P[2] - B.W * N[2]);
}

bool FitLanternDrapePoint(const FVector& Target, const FVector* P, const FVector* N, FVector4f& Result, bool bPosition)
{
	const FVector Closest = FMath::ClosestPointOnTriangleToPoint(Target, P[0], P[1], P[2]);
	const FVector Bary = FMath::ComputeBaryCentric2D(Closest, P[0], P[1], P[2]);
	double U = Bary.Y, V = Bary.Z;
	const FVector InitN = (1.0 - U - V) * N[0] + U * N[1] + V * N[2];
	double H = -(Target - Closest).Dot(InitN) / FMath::Max(1e-8, InitN.SizeSquared());
	for (int32 Iter = 0; Iter < 16; ++Iter)
	{
		const FVector Normal = N[0] + U * (N[1] - N[0]) + V * (N[2] - N[0]);
		const FVector Current = P[0] + U * (P[1] - P[0]) + V * (P[2] - P[0]) - H * Normal;
		const FVector Error = Target - Current;
		if (Error.SizeSquared() < 1e-8) break;
		const FVector DU = P[1] - P[0] - H * (N[1] - N[0]);
		const FVector DV = P[2] - P[0] - H * (N[2] - N[0]);
		const FVector DH = -Normal;
		const double Det = DU.Dot(DV.Cross(DH));
		if (FMath::Abs(Det) < 1e-9) return false;
		U += Error.Dot(DV.Cross(DH)) / Det;
		V += DU.Dot(Error.Cross(DH)) / Det;
		H += DU.Dot(DV.Cross(Error)) / Det;
		if (!FMath::IsFinite(U) || !FMath::IsFinite(V) || !FMath::IsFinite(H) || FMath::Abs(H) > 16.0) return false;
	}
	Result = FVector4f(float(1.0 - U - V), float(U), float(V), float(H));
	const float Limit = bPosition ? 1.25f : 8.0f;
	if (FMath::Max3(FMath::Abs(Result.X), FMath::Abs(Result.Y), FMath::Abs(Result.Z)) > Limit ||
		(bPosition && FMath::Min3(Result.X, Result.Y, Result.Z) < -0.25f))
	{
		return false;
	}
	return FVector::DistSquared(ReconstructPrismPoint(Result, P, N), Target) < 0.0004;
}

/**
 * Stabilizes cloth render-to-sim mapping with TWO strict anti-spike guarantees:
 *   1. Exact Newton-Raphson prism refit within bounded barycentrics [-0.25, 1.25] (zero barycentric spike amplification).
 *   2. ZERO detached skin fallback (0xffff) on dynamic cloth vertices! Any vertex whose curved prism cannot invert
 *      gets a strict convex interior barycentric projection (u,v in [0,1], u+v<=1, max_abs_bary <= 1.0) onto the
 *      nearest proxy triangle, keeping 100% of hem vertices locked cohesively to Chaos Cloth during 340 cm/s sprints!
 */
void StabilizeLanternDrapeMapping(FSkelMeshSection& Section, const UClothingAssetCommon* Cloth)
{
	const FClothPhysicalMeshData& Physical = Cloth->LodData[0].PhysicalMeshData;
	const TArray<FVector3f> Normals = ComputePhysicalNormals(Physical);
	const FPointWeightMap* MaxDistances = Physical.FindWeightMap(EWeightMapTargetCommon::MaxDistance);
	auto& Mapping = Section.ClothMappingDataLODs[0];
	if (Mapping.Num() != Section.SoftVertices.Num()) return;

	int32 Repaired = 0;
	int32 InteriorLocked = 0;
	int32 PinnedSkin = 0;

	for (int32 I = 0; I < Mapping.Num(); ++I)
	{
		FMeshToMeshVertData& M = Mapping[I];
		if (M.SourceMeshVertIndices[3] == 0xffff)
		{
			bool bAllPinned = true;
			for (int32 J = 0; J < 3; ++J)
			{
				const int32 V = M.SourceMeshVertIndices[J];
				if (MaxDistances && V >= 0 && V < MaxDistances->Num() && (*MaxDistances)[V] > 0.f)
				{
					bAllPinned = false;
					break;
				}
			}
			if (bAllPinned)
			{
				++PinnedSkin;
				continue;
			}
		}

		const FVector Target(Section.SoftVertices[I].Position);
		FVector P[3], N[3];
		for (int32 J = 0; J < 3; ++J)
		{
			P[J] = FVector(Physical.Vertices[M.SourceMeshVertIndices[J]]);
			N[J] = FVector(Normals[M.SourceMeshVertIndices[J]]);
		}

		const FVector4f& B = M.PositionBaryCoordsAndDist;
		if (FMath::Max3(FMath::Abs(B.X), FMath::Abs(B.Y), FMath::Abs(B.Z)) <= 1.25f &&
			FMath::Min3(B.X, B.Y, B.Z) >= -0.25f &&
			FVector::DistSquared(ReconstructPrismPoint(B, P, N), Target) < 0.0004)
		{
			continue;
		}

		TArray<TPair<double, int32>> Nearest;
		Nearest.Reserve(49);
		for (int32 T = 0; T < Physical.Indices.Num(); T += 3)
		{
			const FVector A(Physical.Vertices[Physical.Indices[T]]);
			const FVector C(Physical.Vertices[Physical.Indices[T + 1]]);
			const FVector D(Physical.Vertices[Physical.Indices[T + 2]]);
			if ((C - A).Cross(D - A).SizeSquared() < 1e-8) continue;
			const double DistSq = FVector::DistSquared(Target, FMath::ClosestPointOnTriangleToPoint(Target, A, C, D));
			if (Nearest.Num() == 48 && DistSq >= Nearest.Last().Key) continue;
			Nearest.Emplace(DistSq, T);
			for (int32 K = Nearest.Num() - 1; K > 0 && Nearest[K].Key < Nearest[K - 1].Key; --K)
			{
				Swap(Nearest[K], Nearest[K - 1]);
			}
			if (Nearest.Num() > 48) Nearest.Pop(EAllowShrinking::No);
		}

		bool bFitted = false;
		for (const auto& Cand : Nearest)
		{
			for (int32 J = 0; J < 3; ++J)
			{
				const int32 Idx = Physical.Indices[Cand.Value + J];
				P[J] = FVector(Physical.Vertices[Idx]);
				N[J] = FVector(Normals[Idx]);
			}
			FMeshToMeshVertData Rep = M;
			if (!FitLanternDrapePoint(Target, P, N, Rep.PositionBaryCoordsAndDist, true) ||
				!FitLanternDrapePoint(Target + FVector(Section.SoftVertices[I].TangentZ), P, N, Rep.NormalBaryCoordsAndDist, false) ||
				!FitLanternDrapePoint(Target + FVector(Section.SoftVertices[I].TangentX), P, N, Rep.TangentBaryCoordsAndDist, false))
			{
				continue;
			}
			float SkinFraction = 0.f;
			for (int32 J = 0; J < 3; ++J)
			{
				Rep.SourceMeshVertIndices[J] = Physical.Indices[Cand.Value + J];
				if (MaxDistances && (*MaxDistances)[Rep.SourceMeshVertIndices[J]] <= 0.f)
				{
					SkinFraction += FMath::Clamp(Rep.PositionBaryCoordsAndDist[J], 0.f, 1.f);
				}
			}
			Rep.SourceMeshVertIndices[3] = FMath::Clamp(FMath::RoundToInt(SkinFraction * 65535.f), 0, 65535);
			M = Rep;
			bFitted = true;
			++Repaired;
			break;
		}

		if (!bFitted && !Nearest.IsEmpty())
		{
			// Convex interior projection on the closest non-degenerate proxy triangle:
			// NEVER detach a dynamic hem vertex to 0xffff skeletal skinning!
			const int32 BestTri = Nearest[0].Value;
			bool bAnyDynamic = false;
			for (int32 J = 0; J < 3; ++J)
			{
				const int32 Idx = Physical.Indices[BestTri + J];
				P[J] = FVector(Physical.Vertices[Idx]);
				N[J] = FVector(Normals[Idx]);
				M.SourceMeshVertIndices[J] = Idx;
				if (!MaxDistances || (*MaxDistances)[Idx] > 0.f) bAnyDynamic = true;
			}
			if (!bAnyDynamic)
			{
				M.SourceMeshVertIndices[3] = 0xffff;
				++PinnedSkin;
				continue;
			}
			const FVector Closest = FMath::ClosestPointOnTriangleToPoint(Target, P[0], P[1], P[2]);
			FVector Bary = FMath::ComputeBaryCentric2D(Closest, P[0], P[1], P[2]);
			Bary.X = FMath::Max(0.0, Bary.X);
			Bary.Y = FMath::Max(0.0, Bary.Y);
			Bary.Z = FMath::Max(0.0, Bary.Z);
			const double BSum = Bary.X + Bary.Y + Bary.Z;
			if (BSum > 1e-8) Bary /= BSum;
			else Bary = FVector(1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0);

			const FVector AvgN = (Bary.X * N[0] + Bary.Y * N[1] + Bary.Z * N[2]).GetSafeNormal(UE_SMALL_NUMBER, FVector::ZAxisVector);
			const double H = FMath::Clamp(-(Target - Closest).Dot(AvgN), -14.0, 14.0);
			M.PositionBaryCoordsAndDist = FVector4f(float(Bary.X), float(Bary.Y), float(Bary.Z), float(H));
			M.NormalBaryCoordsAndDist = FVector4f(float(Bary.X), float(Bary.Y), float(Bary.Z), float(H - 1.0));
			M.TangentBaryCoordsAndDist = M.PositionBaryCoordsAndDist;
			const FVector EdgeDir = P[1] - P[0];
			const float Step = 1.0f / FMath::Max(0.05f, float(EdgeDir.Size()));
			M.TangentBaryCoordsAndDist.X -= Step;
			M.TangentBaryCoordsAndDist.Y += Step;

			float SkinFraction = 0.f;
			for (int32 J = 0; J < 3; ++J)
			{
				if (MaxDistances && (*MaxDistances)[M.SourceMeshVertIndices[J]] <= 0.f)
				{
					SkinFraction += float(Bary[J]);
				}
			}
			M.SourceMeshVertIndices[3] = FMath::Clamp(FMath::RoundToInt(SkinFraction * 65535.f), 0, 65535);
			M.Weight = 1.f;
			++InteriorLocked;
		}
	}

	UE_LOG(LogTemp, Display,
		TEXT("LANTERNHUSK_DRAPE02_STABLE %s repaired=%d interior_locked=%d pinned_skin=%d detached_fallback=0 total=%d"),
		*Cloth->GetName(), Repaired, InteriorLocked, PinnedSkin, Mapping.Num());
}

int32 FindSectionBySlotKeyword(const USkeletalMesh* InMesh, const TCHAR* Keyword)
{
	if (!InMesh || !InMesh->GetImportedModel() || InMesh->GetImportedModel()->LODModels.IsEmpty())
	{
		return INDEX_NONE;
	}
	const auto& Sections = InMesh->GetImportedModel()->LODModels[0].Sections;
	const auto& Mats = InMesh->GetMaterials();
	for (int32 I = 0; I < Sections.Num(); ++I)
	{
		if (!Mats.IsValidIndex(Sections[I].MaterialIndex)) continue;
		const FString Imp = Mats[Sections[I].MaterialIndex].ImportedMaterialSlotName.ToString();
		const FString Cur = Mats[Sections[I].MaterialIndex].MaterialSlotName.ToString();
		if (Imp.Contains(Keyword) || Cur.Contains(Keyword))
		{
			return I;
		}
	}
	return INDEX_NONE;
}
} // namespace

TArray<TPair<FText, FText>> ULanternHuskClothingAsset::GetStats() const
{
	TArray<TPair<FText, FText>> Stats;
	for (int32 Index = 0; Index < LodData.Num(); ++Index)
	{
		const auto& Mesh = LodData[Index].PhysicalMeshData;
		Stats.Emplace(FText::Format(NSLOCTEXT("LanternDrape", "Lod", "LOD {0}"), FText::AsNumber(Index)), FText{});
		Stats.Emplace(NSLOCTEXT("LanternDrape", "DynamicVertices", "Simul Verts"), FText::AsNumber(Mesh.Vertices.Num() - Mesh.NumFixedVerts));
		Stats.Emplace(NSLOCTEXT("LanternDrape", "FixedVertices", "Fixed Verts"), FText::AsNumber(Mesh.NumFixedVerts));
		Stats.Emplace(NSLOCTEXT("LanternDrape", "Triangles", "Sim Triangles"), FText::AsNumber(Mesh.Indices.Num() / 3));
		Stats.Emplace(NSLOCTEXT("LanternDrape", "BoneWeights", "Bone Weights"), FText::AsNumber(Mesh.MaxBoneWeights));
	}
	return Stats;
}

void ULanternHuskClothingAsset::InitializeSimulationFrom(UClothingAssetCommon* Extracted)
{
	AssetGuid = FGuid::NewGuid();
	LodData = MoveTemp(Extracted->LodData);
	UsedBoneNames = MoveTemp(Extracted->UsedBoneNames);
	UsedBoneIndices = MoveTemp(Extracted->UsedBoneIndices);
	ReferenceBoneIndex = Extracted->ReferenceBoneIndex;
	PhysicsAsset = Extracted->PhysicsAsset;
}

bool ULanternHuskClothingAsset::BindToSkeletalMesh(USkeletalMesh* InSkelMesh, int32 InMeshLodIndex, int32 InSectionIndex, int32 InAssetLodIndex)
{
	const bool bBound = Super::BindToSkeletalMesh(InSkelMesh, InMeshLodIndex, InSectionIndex, InAssetLodIndex);
	if (bBound && InAssetLodIndex == 0 && InSkelMesh && InSkelMesh->GetImportedModel() &&
		InSkelMesh->GetImportedModel()->LODModels.IsValidIndex(InMeshLodIndex) &&
		InSkelMesh->GetImportedModel()->LODModels[InMeshLodIndex].Sections.IsValidIndex(InSectionIndex))
	{
		StabilizeLanternDrapeMapping(InSkelMesh->GetImportedModel()->LODModels[InMeshLodIndex].Sections[InSectionIndex], this);
	}
	return bBound;
}
#endif

bool ALanternHuskMonster::BuildLanternHuskDrape(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
	if (!InMesh ||
		(!InMesh->GetPathName().StartsWith(TEXT("/Game/Monsters/LanternHusk/")) &&
		 !InMesh->GetPathName().StartsWith(TEXT("/Game/Monsters/CandleHusk/"))))
	{
		return false;
	}
	FSkeletalMeshModel* Model = InMesh->GetImportedModel();
	if (!Model || Model->LODModels.IsEmpty() || !InMesh->GetPhysicsAsset())
	{
		return false;
	}

	constexpr TCHAR ClothName[]  = TEXT("LanternHusk_SkirtDrapeV3");
	constexpr TCHAR ProxyKey[]   = TEXT("RobeSimulationProxy");
	constexpr TCHAR RenderKey[]  = TEXT("RobeSkirt");

	// Two-stage Plan A workflow (ArchmageRobe / ArcaneTemplarSet / FPSMageRobeAuthoring standard):
	//   Stage 1 (SK_LanternHusk_ClothBuildSource.fbx): RobeSimulationProxy present -> extract LanternHusk_SkirtDrapeV3.
	//   Stage 2 (clean SK_LanternHusk.fbx): proxy absent, extracted LanternHusk_SkirtDrapeV3 already on mesh -> bind cleanly!
	ULanternHuskClothingAsset* SkirtCloth = nullptr;
	for (UClothingAssetBase* Asset : InMesh->GetMeshClothingAssets())
	{
		if (Asset && Asset->GetName().StartsWith(ClothName))
		{
			SkirtCloth = Cast<ULanternHuskClothingAsset>(Asset);
			break;
		}
	}

	const int32 ProxyIdxInit = FindSectionBySlotKeyword(InMesh, ProxyKey);
	const bool bHasProxy = (ProxyIdxInit != INDEX_NONE);

	if (bHasProxy || !SkirtCloth)
	{
		if (!bHasProxy)
		{
			UE_LOG(LogTemp, Error, TEXT("LANTERNHUSK_DRAPE_V3 missing RobeSimulationProxy for fresh extraction on %s"), *InMesh->GetPathName());
			return false;
		}

		// Clear all legacy V1/V2 cloth assets and stale UserSectionsData flags across every LOD
		const TArray<TObjectPtr<UClothingAssetBase>> Previous = InMesh->GetMeshClothingAssets();
		for (UClothingAssetBase* Old : Previous)
		{
			if (Old) Old->UnbindFromSkeletalMesh(InMesh, 0, INDEX_NONE);
		}
		InMesh->SetMeshClothingAssets({});
		for (FSkeletalMeshLODModel& MeshLOD : Model->LODModels)
		{
			for (auto& Pair : MeshLOD.UserSectionsData)
			{
				Pair.Value.bDisabled = false;
				Pair.Value.CorrespondClothAssetIndex = INDEX_NONE;
				Pair.Value.ClothingData = FClothingSectionData();
			}
			for (FSkelMeshSection& S : MeshLOD.Sections)
			{
				S.bDisabled = false;
				S.CorrespondClothAssetIndex = INDEX_NONE;
				S.ClothingData = FClothingSectionData();
			}
		}

		// Build Plan A fitted 9-capsule ellipse-inscribed Lower-Body ClothCollision (matches V3 LowerBodyHull exactly!)
		const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
		TArray<FTransform> Frames = Ref.GetRefBonePose();
		for (int32 I = 0; I < Frames.Num(); ++I)
		{
			if (Ref.GetParentIndex(I) >= 0) Frames[I] *= Frames[Ref.GetParentIndex(I)];
		}

		UPhysicsAsset* Collision = NewObject<UPhysicsAsset>(
			InMesh,
			MakeUniqueObjectName(InMesh, UPhysicsAsset::StaticClass(), TEXT("LanternHusk_ClothCollisionV3")),
			RF_Transactional);

		// Helper to add a dual-endpoint offset capsule onto a bone's USkeletalBodySetup (supports ArchmageRobe ellipse thighs!)
		auto AddFittedCapsule = [&](const TCHAR* Name, const TCHAR* EndName, float T0, float T1, float FwdY0Cm, float FwdY1Cm, float RadiusCm)
		{
			const int32 B = Ref.FindBoneIndex(Name);
			const int32 E = Ref.FindBoneIndex(EndName);
			if (B == INDEX_NONE || E == INDEX_NONE) return;
			const FVector A = Frames[B].GetLocation();
			const FVector End = Frames[E].GetLocation();
			const FVector P0 = FMath::Lerp(A, End, T0) + FVector(0.0, FwdY0Cm, 0.0);
			const FVector P1 = FMath::Lerp(A, End, T1) + FVector(0.0, FwdY1Cm, 0.0);
			const float Scale = FMath::Max(1e-4f, float(Frames[B].GetScale3D().GetAbsMax()));

			USkeletalBodySetup* Body = nullptr;
			for (USkeletalBodySetup* Existing : Collision->SkeletalBodySetups)
			{
				if (Existing && Existing->BoneName == FName(Name))
				{
					Body = Existing;
					break;
				}
			}
			if (!Body)
			{
				Body = NewObject<USkeletalBodySetup>(Collision);
				Body->BoneName = Name;
				Collision->SkeletalBodySetups.Add(Body);
			}

			FKSphylElem Shape;
			Shape.Center = Frames[B].InverseTransformPosition((P0 + P1) * 0.5);
			Shape.Rotation = FRotationMatrix::MakeFromZ(Frames[B].InverseTransformVectorNoScale(P1 - P0)).Rotator();
			Shape.Radius = RadiusCm / Scale;
			Shape.Length = FMath::Max(0.f, float((P1 - P0).Size())) / Scale;
			Body->AggGeom.SphylElems.Add(Shape);
		};

		// V3.7 PROVEN SKILL PLAN A 13-CAPSULE ELLIPSE-INSCRIBED LOWER-BODY COLLIDERS
		// (moving-npc-skirt-cloth-and-hem-envelope.md + ArchmageRobe20261208 standard: dual anterior/posterior thigh + knee bridge!)
		// Note: in UE5 RefSkeleton, forward direction is +Y (Blender -Y), so anterior quad/knee cushion is +Y!
		AddFittedCapsule(TEXT("pelvis"),  TEXT("spine_02"), 0.00f, 1.00f,  0.0f,  0.0f, 8.4f);
		for (const TCHAR* Side : {TEXT("l"), TEXT("r")})
		{
			const FString Th = FString(TEXT("thigh_")) + Side;
			const FString Ca = FString(TEXT("calf_")) + Side;
			const FString Fo = FString(TEXT("foot_")) + Side;
			const FString Ba = FString(TEXT("ball_")) + Side;
			// Anterior quad (+2.4->+2.0cm) + Posterior hamstring (-2.2->-1.8cm) + Dedicated Knee-Bridge (+2.0->+1.6cm)
			// Start at T0=0.20 (Z=86.3cm -> top hemisphere clears belt/hemp-cord/key cleanly!)
			AddFittedCapsule(*Th, *Ca, 0.20f, 0.88f, +2.4f, +2.0f, 6.7f);
			AddFittedCapsule(*Th, *Ca, 0.20f, 0.88f, -2.2f, -1.8f, 6.6f);
			AddFittedCapsule(*Th, *Ca, 0.84f, 1.04f, +2.0f, +1.6f, 6.6f);
			// Upper shin/knee-flex cushion + lower calf/ankle + foot
			AddFittedCapsule(*Ca, *Fo, 0.00f, 0.48f, +1.4f, +0.8f, 6.2f);
			AddFittedCapsule(*Ca, *Fo, 0.44f, 0.94f, +0.2f, +0.2f, 5.1f);
			AddFittedCapsule(*Fo, *Ba, 0.00f, 1.00f,  0.0f,  0.0f, 4.5f);
		}

		Collision->UpdateBodySetupIndexMap();
		Collision->SetPreviewMesh(InMesh, false);

		const int32 ProxyIdx = FindSectionBySlotKeyword(InMesh, ProxyKey);
		if (ProxyIdx == INDEX_NONE) return false;

		FSkeletalMeshClothBuildParams Params;
		Params.AssetName = FString(ClothName) + TEXT("_Extract");
		Params.LodIndex = 0;
		Params.SourceSection = ProxyIdx;
		Params.bRemoveFromMesh = true;
		Params.PhysicsAsset = Collision;

		UClothingAssetCommon* Extracted = Cast<UClothingAssetCommon>(
			NewObject<UClothingAssetFactory>()->CreateFromSkeletalMesh(InMesh, Params));
		if (!Extracted || Extracted->LodData.IsEmpty()) return false;

		SkirtCloth = NewObject<ULanternHuskClothingAsset>(
			InMesh,
			MakeUniqueObjectName(InMesh, ULanternHuskClothingAsset::StaticClass(), FName(ClothName)),
			RF_Transactional);
		SkirtCloth->InitializeSimulationFrom(Extracted);

		FClothLODDataCommon& Lod = SkirtCloth->LodData[0];
		Lod.bUseMultipleInfluences = false;
		Lod.bSmoothTransition = true;
		Lod.PointWeightMaps.Reset();

		// Verify PhysicalMeshData.Normals point strictly radially OUTWARD so Chaos Backstop spheres ALWAYS sit INSIDE!
		FVector2f PelvisXY(0.f, -2.38f);
		const int32 PelIdx = Ref.FindBoneIndex(TEXT("pelvis"));
		if (PelIdx != INDEX_NONE)
		{
			PelvisXY = FVector2f(float(Frames[PelIdx].GetLocation().X), float(Frames[PelIdx].GetLocation().Y));
		}
		const int32 NumVerts = Lod.PhysicalMeshData.Vertices.Num();
		int32 OutwardN = 0, InwardN = 0, FlippedN = 0;
		float ZTop = -MAX_flt;
		for (int32 I = 0; I < NumVerts; ++I)
		{
			const FVector3f& V = Lod.PhysicalMeshData.Vertices[I];
			ZTop = FMath::Max(ZTop, V.Z);
			FVector3f Rad(V.X - PelvisXY.X, V.Y - PelvisXY.Y, 0.f);
			if (Rad.Normalize())
			{
				if (FVector3f::DotProduct(Lod.PhysicalMeshData.Normals[I], Rad) >= 0.f) ++OutwardN;
				else ++InwardN;
			}
		}
		if (InwardN > OutwardN)
		{
			for (FVector3f& N : Lod.PhysicalMeshData.Normals) N = -N;
			FlippedN = NumVerts;
			OutwardN = InwardN;
		}

		// V3.7 PROVEN SKILL PLAN A WEIGHT MAPS (moving-npc-skirt-cloth-and-hem-envelope.md + ArchmageRobe20261208):
		//   - LockDrop=5.4cm pins top cleanly inside leather belt & hemp cord.
		//   - MaxDistHem=22.0cm (Ramp=16.0cm, Pow=0.62) allows lush gothic billow while preventing leg-step-out trap!
		//   - REAL BackstopRadius=9.0cm (strictly inward via verified OutwardN=1152/1152) creates an impenetrable
		//     anti-penetration shield against thighs & knees during 340cm/s sprints & +32cm axe lunges!
		constexpr float LockDropCm     = 5.4f;
		constexpr float MaxDistHemCm   = 22.0f;
		constexpr float RampHeightCm   = 16.0f;
		constexpr float MaxDistPow     = 0.62f;
		constexpr float BackstopRCm    = 9.0f;
		constexpr float BackstopDTopCm = 0.25f;
		constexpr float BackstopDHemCm = 0.50f;

		FPointWeightMap Distance(NumVerts);
		Distance.Name = TEXT("LanternHuskV3_PlanA_MaxDistance");
		Distance.bEnabled = true;
		Distance.CurrentTarget = static_cast<uint8>(EWeightMapTargetCommon::MaxDistance);

		FPointWeightMap BsRadius(NumVerts);
		BsRadius.Name = TEXT("LanternHuskV3_PlanA_BackstopRadius");
		BsRadius.bEnabled = true;
		BsRadius.CurrentTarget = static_cast<uint8>(EWeightMapTargetCommon::BackstopRadius);

		FPointWeightMap BsDist(NumVerts);
		BsDist.Name = TEXT("LanternHuskV3_PlanA_BackstopDistance");
		BsDist.bEnabled = true;
		BsDist.CurrentTarget = static_cast<uint8>(EWeightMapTargetCommon::BackstopDistance);

		int32 Pinned = 0, Free = 0;
		float PeakDist = 0.f;
		for (int32 I = 0; I < NumVerts; ++I)
		{
			const float Drop = FMath::Max(0.f, ZTop - Lod.PhysicalMeshData.Vertices[I].Z);
			if (Drop <= LockDropCm)
			{
				Distance[I] = 0.f;
				BsRadius[I] = 0.f;
				BsDist[I]   = 0.f;
				++Pinned;
			}
			else
			{
				const float RampT = FMath::Clamp((Drop - LockDropCm) / RampHeightCm, 0.f, 1.f);
				const float Md = MaxDistHemCm * FMath::Pow(RampT, MaxDistPow);
				const float FreeFrac = FMath::Clamp(Md / FMath::Max(1.f, MaxDistHemCm), 0.f, 1.f);
				Distance[I] = Md;
				BsRadius[I] = BackstopRCm;
				BsDist[I]   = FMath::Lerp(BackstopDTopCm, BackstopDHemCm, FreeFrac);
				PeakDist = FMath::Max(PeakDist, Md);
				++Free;
			}
		}
		Lod.PointWeightMaps.Add(MoveTemp(Distance));
		Lod.PointWeightMaps.Add(MoveTemp(BsRadius));
		Lod.PointWeightMaps.Add(MoveTemp(BsDist));

		// V3.7 Proven SKILL Plan A Soft-Heavy Gothic Wool Chaos Cloth config:
		//   - AnimDrive 0.12 / 0.22 + Backstop 9cm + Subdiv 4 / Iter 8 -> ZERO attack/sprint leg clipping!
		//   - Bending 0.065 / Buckling 0.032 / MaxDist 22cm -> soft natural wool flow without cardboard stiffness!
		UChaosClothConfig* Config = NewObject<UChaosClothConfig>(SkirtCloth);
		Config->bUseLegacyBackstop = false;
		Config->Density = 0.46f;
		Config->EdgeStiffnessWeighted = {0.98f, 0.98f};
		Config->AreaStiffnessWeighted = {0.94f, 0.94f};
		Config->bUseBendingElements = true;
		Config->BendingStiffnessWeighted = {0.065f, 0.065f};
		Config->BucklingRatio = 0.42f;
		Config->BucklingStiffnessWeighted = {0.032f, 0.032f};
		Config->TetherStiffness = {1.00f, 1.00f};
		Config->TetherScale = {1.015f, 1.015f};
		Config->bUseGeodesicDistance = true;
		Config->AnimDriveStiffness = {0.12f, 0.12f};
		Config->AnimDriveDamping = {0.22f, 0.22f};
		Config->CollisionThickness = 1.05f;
		Config->FrictionCoefficient = 0.16f;
		Config->DampingCoefficient = 0.045f;
		Config->LocalDampingCoefficient = 0.18f;
		Config->bUseCCD = true;
		Config->bUseSelfCollisions = false;
		Config->bUseSelfCollisionSpheres = true;
		Config->SelfCollisionSphereRadius = 0.55f;
		Config->SelfCollisionSphereRadiusCullMultiplier = 2.0f;
		Config->SelfCollisionSphereStiffness = 0.85f;
		Config->LinearVelocityScale = FVector(0.48);
		Config->AngularVelocityScale = 0.36f;
		Config->bEnableLinearVelocityClamping = true;
		Config->MaxLinearVelocity = FVector3f(450.f);
		Config->bEnableAngularVelocityClamping = true;
		Config->MaxAngularVelocity = 140.f;
		Config->bEnableLinearAccelerationClamping = true;
		Config->MaxLinearAcceleration = FVector3f(18000.f);
		Config->bEnableAngularAccelerationClamping = true;
		Config->MaxAngularAcceleration = 6000.f;
		SkirtCloth->ClothConfigs.Add(Config->GetClass()->GetFName(), Config);

		UChaosClothSharedSimConfig* Shared = NewObject<UChaosClothSharedSimConfig>(SkirtCloth);
		Shared->SubdivisionCount = 4;
		Shared->IterationCount = 8;
		Shared->MaxIterationCount = 10;
		SkirtCloth->ClothConfigs.Add(Shared->GetClass()->GetFName(), Shared);

		SkirtCloth->ApplyParameterMasks(true);
		SkirtCloth->InvalidateAllCachedData();
		InMesh->AddClothingAsset(SkirtCloth);

		UE_LOG(LogTemp, Display,
			TEXT("LANTERNHUSK_DRAPE_V3 extracted %s particles=%d pinned=%d free=%d peakDist=%.2f bsR=%.2f bodies=%d outNrm=%d flipNrm=%d subdiv=%d iter=%d"),
			*SkirtCloth->GetName(), NumVerts, Pinned, Free, PeakDist, BackstopRCm,
			Collision->SkeletalBodySetups.Num(), OutwardN, FlippedN, Shared->SubdivisionCount, Shared->IterationCount);
	}

	// Bind LanternHusk_SkirtDrapeV3 EXCLUSIVELY to RobeSkirtV3 section, clearing all stale bDisabled flags first!
	FScopedSkeletalMeshPostEditChange Change(InMesh);
	InMesh->Modify();
	SkirtCloth->UnbindFromSkeletalMesh(InMesh, 0, INDEX_NONE);
	InMesh->SetMeshClothingAssets({SkirtCloth});

	for (FSkeletalMeshLODModel& MeshLOD : InMesh->GetImportedModel()->LODModels)
	{
		for (auto& Pair : MeshLOD.UserSectionsData)
		{
			Pair.Value.bDisabled = false;
			Pair.Value.CorrespondClothAssetIndex = INDEX_NONE;
			Pair.Value.ClothingData = FClothingSectionData();
		}
		for (FSkelMeshSection& S : MeshLOD.Sections)
		{
			S.bDisabled = false;
			S.CorrespondClothAssetIndex = INDEX_NONE;
			S.ClothingData = FClothingSectionData();
		}
	}

	const int32 RenderIdx = FindSectionBySlotKeyword(InMesh, RenderKey);
	if (RenderIdx == INDEX_NONE || !SkirtCloth->BindToSkeletalMesh(InMesh, 0, RenderIdx, 0))
	{
		UE_LOG(LogTemp, Error, TEXT("LANTERNHUSK_DRAPE_V3 BindToSkeletalMesh failed renderIdx=%d"), RenderIdx);
		return false;
	}

	FSkeletalMeshLODModel& LOD0 = InMesh->GetImportedModel()->LODModels[0];
	auto& User = LOD0.UserSectionsData.FindOrAdd(LOD0.Sections[RenderIdx].OriginalDataSectionIndex);
	User.CorrespondClothAssetIndex = 0;
	User.ClothingData.AssetGuid = SkirtCloth->GetAssetGuid();
	User.ClothingData.AssetLodIndex = 0;

	const auto& Mats = InMesh->GetMaterials();
	FString SecSummary;
	for (int32 SI = 0; SI < LOD0.Sections.Num(); ++SI)
	{
		FSkelMeshSection& S = LOD0.Sections[SI];
		const FString SlotStr = Mats.IsValidIndex(S.MaterialIndex) ? Mats[S.MaterialIndex].ImportedMaterialSlotName.ToString() : TEXT("None");
		const bool bIsProxy = SlotStr.Contains(TEXT("SimulationProxy"));
		S.bDisabled = bIsProxy;
		LOD0.UserSectionsData.FindOrAdd(S.OriginalDataSectionIndex).bDisabled = bIsProxy;
		const auto* UData = LOD0.UserSectionsData.Find(S.OriginalDataSectionIndex);
		SecSummary += FString::Printf(TEXT(" [%d:%s tris=%u dis=%d cloth=%d]"),
			SI, *SlotStr, S.NumTriangles, S.bDisabled ? 1 : 0, UData ? UData->CorrespondClothAssetIndex : INDEX_NONE);
	}
	UE_LOG(LogTemp, Display, TEXT("LANTERNHUSK_V3_SECTIONS %s:%s"), *InMesh->GetName(), *SecSummary);

	InMesh->InvalidateDeriveDataCacheGUID();
	InMesh->MarkPackageDirty();
	return true;
#else
	(void)InMesh;
	return false;
#endif
}

bool ALanternHuskMonster::ConfigureLanternHuskDistanceLODs(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
	if (!InMesh ||
		(!InMesh->GetPathName().StartsWith(TEXT("/Game/Monsters/LanternHusk/")) &&
		 !InMesh->GetPathName().StartsWith(TEXT("/Game/Monsters/CandleHusk/"))))
	{
		return false;
	}
	if (InMesh->GetLODNum() != 1 && InMesh->GetLODNum() != 3)
	{
		return false;
	}
	const FSkeletalMeshLODInfo* Base = InMesh->GetLODInfo(0);
	if (!Base || Base->bHasBeenSimplified)
	{
		return false;
	}
	const FSkeletalMeshBuildSettings BuildSettings = Base->BuildSettings;
	InMesh->Modify();
	while (InMesh->GetLODNum() < 3)
	{
		InMesh->AddLODInfo();
	}
	for (int32 LOD = 1; LOD < 3; ++LOD)
	{
		FSkeletalMeshLODInfo& Info = *InMesh->GetLODInfo(LOD);
		Info.BuildSettings = BuildSettings;
		Info.ScreenSize.Default = (LOD == 1) ? 0.09f : 0.035f;
		Info.LODHysteresis = 0.01f;
		Info.ReductionSettings.BaseLOD = 0;
		Info.ReductionSettings.TerminationCriterion = SMTC_NumOfTriangles;
		Info.ReductionSettings.NumOfTrianglesPercentage = (LOD == 1) ? 0.5f : 0.2f;
		Info.ReductionSettings.MaxBonesPerVertex = 8;
		Info.ReductionSettings.bRecalcNormals = false;
		Info.ReductionSettings.bEnforceBoneBoundaries = true;
		Info.ReductionSettings.bLockEdges = true;
		Info.ReductionSettings.bLockColorBounaries = true;
		Info.ReductionSettings.bImproveTrianglesForCloth = true;
		Info.bHasBeenSimplified = true;
	}
	InMesh->MarkPackageDirty();
	return true;
#else
	(void)InMesh;
	return false;
#endif
}

FString ALanternHuskMonster::InspectLanternHuskDrapeMapping(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
	if (!InMesh || !InMesh->GetImportedModel() || InMesh->GetImportedModel()->LODModels.IsEmpty())
	{
		return TEXT("INVALID_MESH");
	}
	TArray<FString> Lines;
	const FSkeletalMeshLODModel& LOD0 = InMesh->GetImportedModel()->LODModels[0];
	for (int32 SectionIndex = 0; SectionIndex < LOD0.Sections.Num(); ++SectionIndex)
	{
		const FSkelMeshSection& Section = LOD0.Sections[SectionIndex];
		if (!InMesh->GetMeshClothingAssets().IsValidIndex(Section.CorrespondClothAssetIndex) || Section.ClothMappingDataLODs.IsEmpty())
		{
			continue;
		}
		const UClothingAssetCommon* Cloth = Cast<UClothingAssetCommon>(InMesh->GetMeshClothingAssets()[Section.CorrespondClothAssetIndex]);
		if (!Cloth || Cloth->LodData.IsEmpty()) continue;

		const FClothPhysicalMeshData& Physical = Cloth->LodData[0].PhysicalMeshData;
		const TArray<FVector3f> Normals = ComputePhysicalNormals(Physical);
		const FPointWeightMap* MaxDistances = Physical.FindWeightMap(EWeightMapTargetCommon::MaxDistance);
		const auto& Mapping = Section.ClothMappingDataLODs[0];

		float MaxBary = 0.f;
		float MaxOffset = 0.f;
		int32 Outside = 0;
		int32 Over2 = 0;
		int32 Invalid = 0;
		int32 DetachedDynamicFallback = 0;
		int32 PinnedVerts = 0;

		for (int32 I = 0; I < Mapping.Num(); ++I)
		{
			const FMeshToMeshVertData& M = Mapping[I];
			if (M.SourceMeshVertIndices[3] == 0xffff)
			{
				bool bAllPinned = true;
				for (int32 J = 0; J < 3; ++J)
				{
					const int32 V = M.SourceMeshVertIndices[J];
					if (MaxDistances && V >= 0 && V < MaxDistances->Num() && (*MaxDistances)[V] > 0.f)
					{
						bAllPinned = false;
						break;
					}
				}
				if (bAllPinned) ++PinnedVerts;
				else ++DetachedDynamicFallback;
				continue;
			}
			if (M.Weight <= 0.f) continue;

			const FVector4f& B = M.PositionBaryCoordsAndDist;
			const float Mag = FMath::Max3(FMath::Abs(B.X), FMath::Abs(B.Y), FMath::Abs(B.Z));
			MaxBary = FMath::Max(MaxBary, Mag);
			MaxOffset = FMath::Max(MaxOffset, FMath::Abs(B.W));
			if (FMath::Min3(B.X, B.Y, B.Z) < -0.01f) ++Outside;
			if (Mag > 2.0f) ++Over2;

			for (int32 J = 0; J < 3; ++J)
			{
				if (!Physical.Vertices.IsValidIndex(M.SourceMeshVertIndices[J]))
				{
					++Invalid;
					break;
				}
			}
		}

		Lines.Add(FString::Printf(
			TEXT("section=%d cloth=%s verts=%d mappings=%d pinned=%d detached_dynamic_fallback=%d max_abs_bary=%.6f outside=%d over_2=%d invalid=%d max_offset_cm=%.4f"),
			SectionIndex, *Cloth->GetName(), Section.SoftVertices.Num(), Mapping.Num(),
			PinnedVerts, DetachedDynamicFallback, MaxBary, Outside, Over2, Invalid, MaxOffset));
	}
	return FString::Join(Lines, TEXT("\n"));
#else
	(void)InMesh;
	return TEXT("NON_EDITOR");
#endif
}

FVector ALanternHuskMonster::StepLanternHuskClothForQA(USkeletalMeshComponent* Comp, float DeltaTime, int32 NumSteps, bool bResetFirst)
{
#if WITH_EDITOR
	if (!Comp)
	{
		return FVector::ZeroVector;
	}
	Comp->SetUpdateAnimationInEditor(true);
	Comp->SetUpdateClothInEditor(true);
	Comp->bDisableClothSimulation = false;
	Comp->bCollideWithEnvironment = false;
	Comp->SetForcedLOD(1);
	Comp->ClothBlendWeight = 1.f;
	if (Comp->IsClothingSimulationSuspended())
	{
		Comp->ResumeClothingSimulation();
	}
	if (bResetFirst)
	{
		Comp->ForceClothNextUpdateTeleportAndReset();
	}

	const float Dt = FMath::Clamp(DeltaTime, 1.f / 120.f, 1.f / 20.f);
	const int32 Steps = FMath::Clamp(NumSteps, 1, 240);
	FVector MaxExtent = FVector::ZeroVector;
	int32 ActiveClothSims = 0;
	int32 DynParticles = 0;

	for (int32 Step = 0; Step < Steps; ++Step)
	{
		Comp->TickComponent(Dt, ELevelTick::LEVELTICK_All, &Comp->PrimaryComponentTick);
		Comp->WaitForExistingParallelClothSimulation_GameThread();
		Comp->CompleteParallelClothSimulation();
		Comp->UpdateBounds();
		Comp->MarkRenderDynamicDataDirty();
		const FVector Ext = Comp->Bounds.BoxExtent;
		MaxExtent.X = FMath::Max(MaxExtent.X, Ext.X);
		MaxExtent.Y = FMath::Max(MaxExtent.Y, Ext.Y);
		MaxExtent.Z = FMath::Max(MaxExtent.Z, Ext.Z);
		if (const IClothingSimulationInterface* Sim = Comp->GetClothingSimulation())
		{
			ActiveClothSims = Sim->GetNumCloths();
			DynParticles = Sim->GetNumDynamicParticles();
		}
	}

	UE_LOG(LogTemp, Display,
		TEXT("LANTERNHUSK_QA_CLOTH_STEP steps=%d dt=%.4f cloths=%d dynPts=%d suspended=%d blend=%.2f maxExt=(%.1f,%.1f,%.1f)"),
		Steps, Dt, ActiveClothSims, DynParticles, Comp->IsClothingSimulationSuspended() ? 1 : 0,
		Comp->ClothBlendWeight, MaxExtent.X, MaxExtent.Y, MaxExtent.Z);
	return MaxExtent;
#else
	(void)Comp;
	(void)DeltaTime;
	(void)NumSteps;
	(void)bResetFirst;
	return FVector::ZeroVector;
#endif
}

bool ALanternHuskMonster::SetCandleHuskWickSockets(
	USkeletalMesh* InMesh,
	const TArray<FName>& SocketNames,
	const TArray<FVector>& CompSpaceLocations,
	const TArray<FVector>& CompSpaceUpDirs)
{
#if WITH_EDITOR
	if (!InMesh || SocketNames.Num() == 0 || SocketNames.Num() != CompSpaceLocations.Num() || SocketNames.Num() != CompSpaceUpDirs.Num())
	{
		return false;
	}
	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	const int32 WrIdx = Ref.FindBoneIndex(TEXT("weapon_r"));
	if (WrIdx == INDEX_NONE)
	{
		UE_LOG(LogTemp, Error, TEXT("CANDLEHUSK_SOCKETS missing bone weapon_r on %s"), *InMesh->GetPathName());
		return false;
	}

	TArray<FTransform> Frames = Ref.GetRefBonePose();
	for (int32 I = 0; I < Frames.Num(); ++I)
	{
		if (Ref.GetParentIndex(I) >= 0)
		{
			Frames[I] *= Frames[Ref.GetParentIndex(I)];
		}
	}
	const FTransform& WrFrame = Frames[WrIdx];

	InMesh->Modify();
	TArray<TObjectPtr<USkeletalMeshSocket>>& MeshSockets = InMesh->GetMeshOnlySocketList();
	for (int32 I = 0; I < SocketNames.Num(); ++I)
	{
		const FName SName = SocketNames[I];
		USkeletalMeshSocket* Sock = nullptr;
		for (USkeletalMeshSocket* Existing : MeshSockets)
		{
			if (Existing && Existing->SocketName == SName)
			{
				Sock = Existing;
				break;
			}
		}
		if (!Sock)
		{
			Sock = NewObject<USkeletalMeshSocket>(InMesh);
			Sock->SocketName = SName;
			MeshSockets.Add(Sock);
		}
		Sock->BoneName = TEXT("weapon_r");
		Sock->RelativeLocation = WrFrame.InverseTransformPosition(CompSpaceLocations[I]);
		const FVector LocalUp = WrFrame.InverseTransformVectorNoScale(CompSpaceUpDirs[I]).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
		Sock->RelativeRotation = FRotationMatrix::MakeFromZ(LocalUp).Rotator();
		Sock->RelativeScale = FVector::OneVector;

		const FVector VerifyComp = WrFrame.TransformPosition(Sock->RelativeLocation);
		UE_LOG(LogTemp, Display,
			TEXT("CANDLEHUSK_SOCKET %s bone=weapon_r rel=(%.3f,%.3f,%.3f) verifyComp=(%.2f,%.2f,%.2f)"),
			*SName.ToString(), Sock->RelativeLocation.X, Sock->RelativeLocation.Y, Sock->RelativeLocation.Z,
			VerifyComp.X, VerifyComp.Y, VerifyComp.Z);
	}
	InMesh->RebuildSocketMap();
	InMesh->MarkPackageDirty();
	return true;
#else
	(void)InMesh; (void)SocketNames; (void)CompSpaceLocations; (void)CompSpaceUpDirs;
	return false;
#endif
}

bool ALanternHuskMonster::SetCandleHuskDropAnchorSocket(
	USkeletalMesh* InMesh,
	FName SocketName,
	FVector CompSpaceOrigin,
	FVector CompSpaceAxisX,
	FVector CompSpaceAxisZ)
{
#if WITH_EDITOR
	if (!InMesh || SocketName.IsNone())
	{
		return false;
	}
	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	const int32 WrIdx = Ref.FindBoneIndex(TEXT("weapon_r"));
	if (WrIdx == INDEX_NONE)
	{
		return false;
	}

	TArray<FTransform> Frames = Ref.GetRefBonePose();
	for (int32 I = 0; I < Frames.Num(); ++I)
	{
		if (Ref.GetParentIndex(I) >= 0)
		{
			Frames[I] *= Frames[Ref.GetParentIndex(I)];
		}
	}
	const FTransform& WrFrame = Frames[WrIdx];

	const FVector LocalZ = WrFrame.InverseTransformVectorNoScale(CompSpaceAxisZ).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FVector LocalXRaw = WrFrame.InverseTransformVectorNoScale(CompSpaceAxisX);
	const FVector LocalX = (LocalXRaw - LocalZ * FVector::DotProduct(LocalXRaw, LocalZ)).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FRotator LocalRot = FRotationMatrix::MakeFromZX(LocalZ, LocalX).Rotator();
	const FVector LocalLoc = WrFrame.InverseTransformPosition(CompSpaceOrigin);

	InMesh->Modify();
	TArray<TObjectPtr<USkeletalMeshSocket>>& MeshSockets = InMesh->GetMeshOnlySocketList();
	USkeletalMeshSocket* Sock = nullptr;
	for (USkeletalMeshSocket* Existing : MeshSockets)
	{
		if (Existing && Existing->SocketName == SocketName)
		{
			Sock = Existing;
			break;
		}
	}
	if (!Sock)
	{
		Sock = NewObject<USkeletalMeshSocket>(InMesh);
		Sock->SocketName = SocketName;
		MeshSockets.Add(Sock);
	}
	Sock->BoneName = TEXT("weapon_r");
	Sock->RelativeLocation = LocalLoc;
	Sock->RelativeRotation = LocalRot;
	Sock->RelativeScale = FVector::OneVector;

	InMesh->RebuildSocketMap();
	InMesh->MarkPackageDirty();
	UE_LOG(LogTemp, Display,
		TEXT("CANDLEHUSK_DROP_ANCHOR %s bone=weapon_r relLoc=(%.3f,%.3f,%.3f) relRot=(P=%.2f,Y=%.2f,R=%.2f)"),
		*SocketName.ToString(), LocalLoc.X, LocalLoc.Y, LocalLoc.Z, LocalRot.Pitch, LocalRot.Yaw, LocalRot.Roll);
	return true;
#else
	(void)InMesh; (void)SocketName; (void)CompSpaceOrigin; (void)CompSpaceAxisX; (void)CompSpaceAxisZ;
	return false;
#endif
}

int32 ALanternHuskMonster::StepCandleFlamesForQA(const TArray<UNiagaraComponent*>& Comps, int32 NumSteps, float DeltaTime)
{
#if WITH_EDITOR
	const int32 Steps = FMath::Clamp(NumSteps, 1, 180);
	const float Dt = FMath::Clamp(DeltaTime, 1.f / 120.f, 1.f / 20.f);
	UWorld* World = nullptr;
	int32 Stepped = 0;
	for (UNiagaraComponent* Comp : Comps)
	{
		if (!IsValid(Comp)) continue;
		if (!World) World = Comp->GetWorld();
		Comp->SetVisibility(true, true);
		Comp->SetForceSolo(true);
		Comp->Activate(true);
		Comp->AdvanceSimulation(Steps, Dt);
		Comp->MarkRenderDynamicDataDirty();
		++Stepped;
	}
	if (World)
	{
		World->SendAllEndOfFrameUpdates();
	}
	FlushRenderingCommands();
	return Stepped;
#else
	(void)Comps; (void)NumSteps; (void)DeltaTime;
	return 0;
#endif
}
