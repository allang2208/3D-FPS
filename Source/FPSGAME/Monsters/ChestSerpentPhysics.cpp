#include "ChestSerpentElite.h"
#include "Engine/SkeletalMesh.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

// ============================================================================
// Editor Authoring: 17-Body Combat Hitbox PhysicsAsset (CTF_UseSimpleAsComplex)
// Covers hinged chest head (chest_lower + chest_lid headshot weakspot!), raised
// cobra neck, and full 3.5 m muscular python torso & tail so every shot/melee
// hit registers cleanly along the entire 4.8 m creature!
// ============================================================================
bool AChestSerpentElite::PrepareChestSerpentPhysics(USkeletalMesh* InMesh, bool bApply)
{
#if WITH_EDITOR
	if (!InMesh || !InMesh->GetPhysicsAsset()) return false;
	UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	UE_LOG(LogTemp, Display, TEXT("CHESTSERPENT_PHYSICS_BEFORE asset=%s bodies=%d constraints=%d"),
		*Asset->GetPathName(), Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num());
	if (!bApply) return true;
	if (Ref.FindBoneIndex(TEXT("chest_lower")) == INDEX_NONE || Ref.FindBoneIndex(TEXT("body_01")) == INDEX_NONE)
		return false;

	TArray<FTransform> Frames = Ref.GetRefBonePose();
	for (int32 I = 0; I < Frames.Num(); ++I)
		if (Ref.GetParentIndex(I) >= 0) Frames[I] = Frames[I] * Frames[Ref.GetParentIndex(I)];

	Asset->Modify();
	Asset->SkeletalBodySetups.Reset();
	Asset->ConstraintSetup.Reset();
	Asset->CollisionDisableTable.Reset();

	auto FinalizeBody = [&](USkeletalBodySetup* Body, bool bNoCollision)
	{
		Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		Body->PhysicsType = PhysType_Default;
		Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
		Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Body->DefaultInstance.SetCollisionEnabled(bNoCollision ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryOnly);
		Body->InvalidatePhysicsData();
		Body->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(Body);
	};

	auto AddSphereBody = [&](const TCHAR* BoneName, float RadiusCm, const FVector& CompOffset, bool bNoCollision, bool bForBounds)
	{
		const int32 Idx = Ref.FindBoneIndex(BoneName);
		if (Idx == INDEX_NONE) return;
		const FTransform& BoneT = Frames[Idx];
		auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = BoneName;
		Body->bConsiderForBounds = bForBounds;
		FKSphereElem Sph;
		Sph.Center = BoneT.InverseTransformPosition(BoneT.GetLocation() + CompOffset);
		Sph.Radius = RadiusCm / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
		Body->AggGeom.SphereElems.Add(Sph);
		FinalizeBody(Body, bNoCollision);
	};

	auto AddBoxBody = [&](const TCHAR* BoneName, const FVector& CompCenter, const FVector& ExtentCm)
	{
		const int32 Idx = Ref.FindBoneIndex(BoneName);
		if (Idx == INDEX_NONE) return;
		const FTransform& BoneT = Frames[Idx];
		auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = BoneName;
		Body->bConsiderForBounds = true;
		const FTransform LocalT = FTransform(FQuat::Identity, CompCenter).GetRelativeTransform(BoneT);
		const float ScaleInv = 1.f / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
		FKBoxElem Box;
		Box.Center = LocalT.GetLocation();
		Box.Rotation = LocalT.GetRotation().Rotator();
		Box.X = ExtentCm.X * 2.f * ScaleInv;
		Box.Y = ExtentCm.Y * 2.f * ScaleInv;
		Box.Z = ExtentCm.Z * 2.f * ScaleInv;
		Body->AggGeom.BoxElems.Add(Box);
		FinalizeBody(Body, false);
	};

	auto AddCapsuleBody = [&](const TCHAR* StartBone, const TCHAR* EndBone, float RadiusCm)
	{
		const int32 SIdx = Ref.FindBoneIndex(StartBone);
		const int32 EIdx = Ref.FindBoneIndex(EndBone);
		if (SIdx == INDEX_NONE || EIdx == INDEX_NONE) return;
		const FTransform& BoneT = Frames[SIdx];
		const FVector A = BoneT.GetLocation();
		const FVector B = Frames[EIdx].GetLocation();
		const FVector Delta = B - A;
		const float Len = Delta.Size();
		if (Len < 4.f) return;

		auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = StartBone;
		Body->bConsiderForBounds = true;

		const FVector MidWorld = 0.5f * (A + B);
		const FQuat WorldRot = FRotationMatrix::MakeFromZ(Delta / Len).ToQuat();
		const FTransform LocalT = FTransform(WorldRot, MidWorld).GetRelativeTransform(BoneT);
		const float ScaleInv = 1.f / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));

		FKSphylElem Cap;
		Cap.Center = LocalT.GetLocation();
		Cap.Rotation = LocalT.GetRotation().Rotator();
		Cap.Radius = RadiusCm * ScaleInv;
		Cap.Length = FMath::Max(4.f, Len - RadiusCm * 0.45f) * ScaleInv;
		Body->AggGeom.SphylElems.Add(Cap);
		FinalizeBody(Body, false);
	};

	// 1) Root container (NoCollision)
	AddSphereBody(TEXT("root"), 2.f, FVector::ZeroVector, true, false);

	// 2) Massive iron-bound treasure chest lower coffer & hinged barrel lid!
	// Note: In UE imported space (+Y forward = Blender -Y), chest spans X=[-56,56], Y=[+36,+100], Z=[93..189] cm
	const int32 LowerIdx  = Ref.FindBoneIndex(TEXT("chest_lower"));
	const int32 LidIdx    = Ref.FindBoneIndex(TEXT("chest_lid"));
	const int32 TongueIdx = Ref.FindBoneIndex(TEXT("tongue_01"));
	const FVector ChestFwd = (LowerIdx != INDEX_NONE && TongueIdx != INDEX_NONE)
		? (Frames[TongueIdx].GetLocation() - Frames[LowerIdx].GetLocation()).GetSafeNormal2D(UE_SMALL_NUMBER, FVector(0.f, 1.f, 0.f))
		: FVector(0.f, 1.f, 0.f);
	if (LowerIdx != INDEX_NONE)
	{
		const FVector L = Frames[LowerIdx].GetLocation();
		AddBoxBody(TEXT("chest_lower"), L + ChestFwd * 16.f + FVector(0.f, 0.f, -8.f), FVector(52.f, 34.f, 24.f));
	}
	if (LidIdx != INDEX_NONE)
	{
		const FVector U = Frames[LidIdx].GetLocation();
		AddBoxBody(TEXT("chest_lid"), U + ChestFwd * 24.f + FVector(0.f, 0.f, 18.f), FVector(50.f, 32.f, 22.f));
	}

	// 3) 4 muscular cobra neck capsules
	AddCapsuleBody(TEXT("neck_01"), TEXT("neck_02"), 22.f);
	AddCapsuleBody(TEXT("neck_02"), TEXT("neck_03"), 22.f);
	AddCapsuleBody(TEXT("neck_03"), TEXT("neck_04"), 21.f);
	AddCapsuleBody(TEXT("neck_04"), TEXT("neck_05"), 21.f);

	// 4) 7 paired muscular python body capsules (body_01..14)
	AddCapsuleBody(TEXT("body_01"), TEXT("body_03"), 22.f);
	AddCapsuleBody(TEXT("body_03"), TEXT("body_05"), 22.f);
	AddCapsuleBody(TEXT("body_05"), TEXT("body_07"), 21.f);
	AddCapsuleBody(TEXT("body_07"), TEXT("body_09"), 20.f);
	AddCapsuleBody(TEXT("body_09"), TEXT("body_11"), 18.f);
	AddCapsuleBody(TEXT("body_11"), TEXT("body_13"), 16.f);
	AddCapsuleBody(TEXT("body_13"), TEXT("tail_01"), 14.f);

	// 5) 3 tapering tail capsules (tail_01..06)
	AddCapsuleBody(TEXT("tail_01"), TEXT("tail_03"), 11.f);
	AddCapsuleBody(TEXT("tail_03"), TEXT("tail_05"), 8.f);
	AddCapsuleBody(TEXT("tail_05"), TEXT("tail_06"), 5.5f);

	Asset->UpdateBodySetupIndexMap();
	Asset->UpdateBoundsBodiesArray();
	Asset->PostEditChange();
	Asset->MarkPackageDirty();

	UE_LOG(LogTemp, Display, TEXT("CHESTSERPENT_PHYSICS_DONE asset=%s bodies=%d"),
		*Asset->GetPathName(), Asset->SkeletalBodySetups.Num());
	return Asset->SkeletalBodySetups.Num() >= 15;
#else
	return false;
#endif
}
