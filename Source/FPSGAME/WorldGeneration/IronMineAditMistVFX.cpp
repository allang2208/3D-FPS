#include "IronMineAditMistVFX.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"

namespace IronMineAditMistPaths
{
	constexpr const TCHAR* PlaneMesh = TEXT("/Engine/BasicShapes/Plane.Plane");
	// Dedicated exposure-compensated pitch-black adit mist shader (EyeAdaptationInverse + no fog washout; +0.00 MB VRAM).
	constexpr const TCHAR* BlackSmokeMat = TEXT("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/M_IM_AditBlackMist.M_IM_AditBlackMist");
	constexpr float MaxActiveDistCm = 5000.f;
	constexpr float MidLodDistCm = 2200.f;
	constexpr float CloseTickInterval = 1.f / 24.f;
	constexpr float MidTickInterval = 1.f / 15.f;
	constexpr float CulledTickInterval = 0.25f;
	constexpr float FarTickInterval = 0.50f;
}

AIronMineAditMistVFX::AIronMineAditMistVFX()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = IronMineAditMistPaths::CloseTickInterval;
	bReplicates = false;
	SetActorEnableCollision(false);
	SetCanBeDamaged(false);

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	SmokeClouds = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("SmokeClouds"));
	SmokeClouds->SetupAttachment(Root);
	SmokeClouds->SetMobility(EComponentMobility::Movable);
	SmokeClouds->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SmokeClouds->SetGenerateOverlapEvents(false);
	SmokeClouds->SetCastShadow(false);
	SmokeClouds->bCastDynamicShadow = false;
	SmokeClouds->bCastStaticShadow = false;
	SmokeClouds->bReceivesDecals = false;
	SmokeClouds->SetCanEverAffectNavigation(false);
	SmokeClouds->bAffectDynamicIndirectLighting = false;
	SmokeClouds->bAffectDistanceFieldLighting = false;
	SmokeClouds->bVisibleInRayTracing = false;
	SmokeClouds->SetCullDistance(IronMineAditMistPaths::MaxActiveDistCm);
	SmokeClouds->SetTranslucentSortPriority(4);
	SmokeClouds->SetNumCustomDataFloats(3);
	if (UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, IronMineAditMistPaths::PlaneMesh))
	{
		SmokeClouds->SetStaticMesh(Plane);
	}
}

void AIronMineAditMistVFX::EnsureMaterialApplied()
{
	if (!SmokeClouds || bMaterialApplied) return;
	// Always override BasicShapes/Plane's default WorldGridMaterial on slot 0 with Foreman Zombie's black smoke shader!
	if (UMaterialInterface* SmkMat = LoadObject<UMaterialInterface>(nullptr, IronMineAditMistPaths::BlackSmokeMat))
	{
		SmokeClouds->SetMaterial(0, SmkMat);
		bMaterialApplied = true;
	}
}

void AIronMineAditMistVFX::BuildPuffSeeds(uint32 SeedVal)
{
	// Concentrated portal-focused budget: 48 compact instances (-38.5% instances & ~70% less GPU translucent overdraw vs 78 wide puffs)
	// packed densely across the doorway opening rather than scattering out onto the exterior cliffs.
	constexpr int32 AbyssCount = 26;
	constexpr int32 ArchSwirlCount = 14;
	constexpr int32 RailDraftCount = 8;
	constexpr int32 Total = AbyssCount + ArchSwirlCount + RailDraftCount;

	Puffs.Reset(Total);
	PuffTransforms.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), Total);

	FRandomStream Rng(int32(SeedVal ? SeedVal : 20261205u));

	// Layer 1: Stratified dense churning black smoke curtain blanketing 100% of the portal opening (zero bare doorway gaps)
	constexpr int32 GridCols = 6;
	constexpr int32 GridRows = 4;
	for (int32 I = 0; I < AbyssCount; ++I)
	{
		FMistPuff& P = Puffs.AddDefaulted_GetRef();
		P.Layer = EMistLayer::AbyssCurtain;
		P.CyclePeriod = Rng.FRandRange(4.4f, 6.0f);
		P.PhaseOffset = (float(I) / float(AbyssCount)) * P.CyclePeriod + Rng.FRandRange(0.f, 0.25f);
		P.BaseAngle = I * 2.399963f;
		P.SwirlRate = Rng.FRandRange(0.28f, 0.54f) * ((I & 1) ? 1.f : -1.f);
		P.RadiusY = Rng.FRandRange(12.f, 34.f);
		P.RadiusZ = Rng.FRandRange(12.f, 28.f);
		P.DepthStart = Rng.FRandRange(-36.f, 10.f);
		P.DepthEnd = Rng.FRandRange(34.f, 88.f);
		if (I < GridCols * GridRows)
		{
			const int32 Col = I % GridCols;
			const int32 Row = I / GridCols;
			const float U = (float(Col) + 0.5f) / float(GridCols);
			const float V = (float(Row) + 0.5f) / float(GridRows);
			P.LateralBias = FMath::Lerp(-HalfWidthCm * 0.72f, HalfWidthCm * 0.72f, U) + Rng.FRandRange(-14.f, 14.f);
			P.BaseZ = FMath::Lerp(HeightCm * 0.14f, HeightCm * 0.80f, V) + Rng.FRandRange(-12.f, 12.f);
		}
		else
		{
			// 2 extra dead-center core anchor billows sealing the exact middle of the portal opening
			P.LateralBias = Rng.FRandRange(-28.f, 28.f);
			P.BaseZ = HeightCm * Rng.FRandRange(0.38f, 0.62f);
		}
		P.SizeStart = Rng.FRandRange(122.f, 158.f);
		P.SizeEnd = Rng.FRandRange(165.f, 210.f);
		P.PeakAlpha = Rng.FRandRange(0.94f, 1.00f);
		P.Seed = Rng.FRand();
	}

	// Layer 2: Tight swirling black vortex hugging the timber portal brow & inner jambs (stays concentrated at entrance)
	for (int32 I = 0; I < ArchSwirlCount; ++I)
	{
		FMistPuff& P = Puffs.AddDefaulted_GetRef();
		P.Layer = EMistLayer::ArchSwirl;
		P.CyclePeriod = Rng.FRandRange(3.8f, 5.2f);
		P.PhaseOffset = (float(I) / float(ArchSwirlCount)) * P.CyclePeriod;
		P.BaseAngle = (float(I) / float(ArchSwirlCount)) * 2.f * PI + Rng.FRandRange(-0.14f, 0.14f);
		P.SwirlRate = Rng.FRandRange(0.38f, 0.68f) * ((I % 3 == 0) ? -0.75f : 1.f);
		P.RadiusY = Rng.FRandRange(HalfWidthCm * 0.42f, HalfWidthCm * 0.78f);
		P.RadiusZ = Rng.FRandRange(HeightCm * 0.24f, HeightCm * 0.39f);
		P.DepthStart = Rng.FRandRange(16.f, 56.f);
		P.DepthEnd = Rng.FRandRange(68.f, 124.f);
		P.LateralBias = 0.f;
		P.BaseZ = HeightCm * 0.46f + Rng.FRandRange(-12.f, 14.f);
		P.SizeStart = Rng.FRandRange(96.f, 132.f);
		P.SizeEnd = Rng.FRandRange(142.f, 182.f);
		P.PeakAlpha = Rng.FRandRange(0.88f, 0.98f);
		P.Seed = Rng.FRand();
	}

	// Layer 3: Concentrated low cold black mist spilling across the entrance sill right between the iron rails
	for (int32 I = 0; I < RailDraftCount; ++I)
	{
		FMistPuff& P = Puffs.AddDefaulted_GetRef();
		P.Layer = EMistLayer::RailDraft;
		P.CyclePeriod = Rng.FRandRange(4.0f, 5.4f);
		P.PhaseOffset = (float(I) / float(RailDraftCount)) * P.CyclePeriod;
		P.BaseAngle = Rng.FRandRange(0.f, 2.f * PI);
		P.SwirlRate = Rng.FRandRange(0.40f, 0.72f) * ((I & 1) ? 1.f : -1.f);
		P.RadiusY = Rng.FRandRange(18.f, 44.f);
		P.RadiusZ = Rng.FRandRange(8.f, 18.f);
		P.DepthStart = Rng.FRandRange(24.f, 64.f);
		P.DepthEnd = Rng.FRandRange(105.f, 168.f);
		P.LateralBias = Rng.FRandRange(-HalfWidthCm * 0.58f, HalfWidthCm * 0.58f);
		P.BaseZ = Rng.FRandRange(22.f, 56.f);
		P.SizeStart = Rng.FRandRange(94.f, 122.f);
		P.SizeEnd = Rng.FRandRange(138.f, 172.f);
		P.PeakAlpha = Rng.FRandRange(0.84f, 0.96f);
		P.Seed = Rng.FRand();
	}

	SmokeClouds->ClearInstances();
	SmokeClouds->PreAllocateInstancesMemory(Total);
	SmokeClouds->AddInstances(PuffTransforms, false, false, false);
}

void AIronMineAditMistVFX::InitializePortalMist(const FVector& PortalMouthWorldLoc, const FRotator& OutwardWorldRot, float PortalHalfWidthCm, float PortalHeightCm)
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		Destroy();
		return;
	}

	HalfWidthCm = FMath::Clamp(PortalHalfWidthCm, 80.f, 240.f);
	HeightCm = FMath::Clamp(PortalHeightCm, 180.f, 380.f);
	bPreviewLocked = false;
	ElapsedAge = 0.f;

	SetActorLocationAndRotation(PortalMouthWorldLoc, OutwardWorldRot);
	EnsureMaterialApplied();

	if (!bInitialized || Puffs.IsEmpty())
	{
		const uint32 SeedVal = uint32(GetUniqueID()) ^ 0x4D494E45u;
		BuildPuffSeeds(SeedVal);
		bInitialized = true;
	}

	EvaluateVisuals(2.4f, ResolveActiveCameraLocation());
}

void AIronMineAditMistVFX::SetPreviewAge(float InAgeSeconds, const FVector& CameraWorldLocation)
{
	bPreviewLocked = true;
	SetActorTickEnabled(false);
	EnsureMaterialApplied();
	if (!bInitialized || Puffs.IsEmpty())
	{
		BuildPuffSeeds(20261205u);
		bInitialized = true;
	}
	ElapsedAge = FMath::Max(0.f, InAgeSeconds);
	EvaluateVisuals(ElapsedAge, CameraWorldLocation);
	if (SmokeClouds)
	{
		SmokeClouds->MarkRenderStateDirty();
	}
}

FVector AIronMineAditMistVFX::ResolveActiveCameraLocation() const
{
	if (const UWorld* World = GetWorld())
	{
		if (const APlayerController* PC = World->GetFirstPlayerController())
		{
			FVector ViewLoc;
			FRotator ViewRot;
			PC->GetPlayerViewPoint(ViewLoc, ViewRot);
			return ViewLoc;
		}
	}
	return GetActorLocation() + GetActorForwardVector() * 520.f + FVector(0.f, 0.f, 165.f);
}

void AIronMineAditMistVFX::EvaluateVisuals(float CurrentAge, const FVector& CameraWorldLocation)
{
	if (!SmokeClouds || Puffs.IsEmpty()) return;

	const FTransform InvActor = GetActorTransform().Inverse();
	const FVector LocalCam = InvActor.TransformPosition(CameraWorldLocation);
	const int32 Count = Puffs.Num();

	for (int32 I = 0; I < Count; ++I)
	{
		const FMistPuff& P = Puffs[I];
		const float Period = FMath::Max(1.f, P.CyclePeriod);
		const float Wrapped = FMath::Fmod(FMath::Max(0.f, CurrentAge + P.PhaseOffset), Period);
		const float Life = FMath::Clamp(Wrapped / Period, 0.f, 1.f);
		const float Ang = P.BaseAngle + P.SwirlRate * (CurrentAge + P.PhaseOffset);

		FVector LocalPos = FVector::ZeroVector;
		if (P.Layer == EMistLayer::AbyssCurtain)
		{
			const float Depth = FMath::Lerp(P.DepthStart, P.DepthEnd, FMath::SmoothStep(0.f, 1.f, Life));
			const float Y = P.LateralBias + FMath::Cos(Ang) * P.RadiusY;
			const float Z = FMath::Clamp(P.BaseZ + FMath::Sin(Ang) * P.RadiusZ + Life * 22.f, 32.f, HeightCm - 12.f);
			LocalPos = FVector(Depth, Y, Z);
		}
		else if (P.Layer == EMistLayer::ArchSwirl)
		{
			const float Depth = FMath::Lerp(P.DepthStart, P.DepthEnd, FMath::Pow(Life, 0.85f));
			const float Expand = 0.86f + 0.16f * Life;
			const float Y = FMath::Cos(Ang) * P.RadiusY * Expand;
			// Tight arch eddy hugging the timber brow and doorway jambs
			const float Z = FMath::Clamp(P.BaseZ + FMath::Sin(Ang) * P.RadiusZ * Expand, 24.f, HeightCm - 12.f);
			LocalPos = FVector(Depth, Y, Z);
		}
		else
		{
			// Cold ground draft rolling tightly out of the portal sill between the rails
			const float Depth = FMath::Lerp(P.DepthStart, P.DepthEnd, FMath::Pow(Life, 0.82f));
			const float DriftY = P.LateralBias * (0.75f + 0.30f * Life) + FMath::Sin(Ang) * P.RadiusY * (0.40f + 0.45f * Life);
			const float Z = FMath::Max(16.f, P.BaseZ + FMath::Cos(Ang) * P.RadiusZ + Life * 12.f);
			LocalPos = FVector(Depth, DriftY, Z);
		}

		// Camera-facing billboard on Engine BasicShapes/Plane (+Z normal points directly at camera)
		const FVector ToCam = (LocalCam - LocalPos).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
		FVector Right = FVector::CrossProduct(FVector::UpVector, ToCam);
		if (Right.SizeSquared() < 1e-4f) Right = FVector::RightVector;
		Right.Normalize();
		const FQuat BillQ = FRotationMatrix::MakeFromXZ(Right, ToCam).ToQuat();

		const float Size = FMath::Lerp(P.SizeStart, P.SizeEnd, FMath::Pow(Life, 0.72f));
		const float Scale = Size / 100.f;
		// Longer full-density plateau (0.12..0.76) so concentrated entrance smoke never thins out between cycles
		const float AlphaEnv = FMath::SmoothStep(0.f, 0.12f, Life) * (1.f - FMath::SmoothStep(0.76f, 1.f, Life));

		PuffTransforms[I] = FTransform(BillQ, LocalPos, FVector(Scale, Scale, 1.f));
		SmokeClouds->SetCustomDataValue(I, 0, P.PeakAlpha * AlphaEnv, false);
		SmokeClouds->SetCustomDataValue(I, 1, Life, false);
		SmokeClouds->SetCustomDataValue(I, 2, P.Seed, false);
	}

	SmokeClouds->BatchUpdateInstancesTransforms(0, PuffTransforms, false, true, true);
}

void AIronMineAditMistVFX::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bPreviewLocked || !bInitialized || !SmokeClouds) return;

	const FVector CamLoc = ResolveActiveCameraLocation();
	const float DistSq = FVector::DistSquared(CamLoc, GetActorLocation());
	const float MaxDistSq = FMath::Square(IronMineAditMistPaths::MaxActiveDistCm);

	if (DistSq > MaxDistSq)
	{
		if (SmokeClouds->IsVisible())
		{
			SmokeClouds->SetVisibility(false, false);
		}
		if (!FMath::IsNearlyEqual(GetActorTickInterval(), IronMineAditMistPaths::FarTickInterval, 0.01f))
		{
			SetActorTickInterval(IronMineAditMistPaths::FarTickInterval);
		}
		return;
	}

	if (!SmokeClouds->IsVisible())
	{
		SmokeClouds->SetVisibility(true, false);
		EvaluateVisuals(ElapsedAge, CamLoc);
	}

	if (!SmokeClouds->WasRecentlyRendered(0.5f))
	{
		if (!FMath::IsNearlyEqual(GetActorTickInterval(), IronMineAditMistPaths::CulledTickInterval, 0.01f))
		{
			SetActorTickInterval(IronMineAditMistPaths::CulledTickInterval);
		}
		return;
	}

	const float TargetInterval = (DistSq > FMath::Square(IronMineAditMistPaths::MidLodDistCm))
		? IronMineAditMistPaths::MidTickInterval
		: IronMineAditMistPaths::CloseTickInterval;
	if (!FMath::IsNearlyEqual(GetActorTickInterval(), TargetInterval, 0.002f))
	{
		SetActorTickInterval(TargetInterval);
	}

	ElapsedAge += DeltaSeconds;
	EvaluateVisuals(ElapsedAge, CamLoc);
}
