#include "SteleCantorLord.h"
#include "DrownedNunWater.h"

#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Engine/SkeletalMesh.h"
#include "Misc/FileHelper.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "UObject/Package.h"
#endif

UDNWaterData* ASteleCantorLord::PrepareSteleCantorWater(const FString& FileName)
{
#if WITH_EDITOR
	TArray<uint8> Bytes;
	if (!FFileHelper::LoadFileToArray(Bytes, *FileName) || Bytes.Num() < 44 || FMemory::Memcmp(Bytes.GetData(), "DNW2", 4) != 0)
	{
		UE_LOG(LogTemp, Error, TEXT("SteleCantor: invalid DNW2 file %s"), *FileName);
		return nullptr;
	}
	const TCHAR* PkgPath = TEXT("/Game/Monsters/SteleCantor/Water/DA_SC_AbyssFlow");
	UPackage* Package = CreatePackage(PkgPath);
	Package->FullyLoad();
	UDNWaterData* Obj = FindObject<UDNWaterData>(Package, TEXT("DA_SC_AbyssFlow"));
	if (!Obj)
	{
		Obj = NewObject<UDNWaterData>(Package, TEXT("DA_SC_AbyssFlow"), RF_Standalone | RF_Public | RF_Transactional);
		FAssetRegistryModule::AssetCreated(Obj);
	}
	Obj->Data = MoveTemp(Bytes);
	Obj->MarkPackageDirty();
	return Obj;
#else
	return nullptr;
#endif
}

bool ASteleCantorLord::PrepareSteleCantorPhysics(USkeletalMesh* BodyMesh)
{
#if WITH_EDITOR
	FAssetCompilingManager::Get().FinishAllCompilation();
	if (!BodyMesh || !BodyMesh->GetPathName().StartsWith(TEXT("/Game/Monsters/SteleCantor/"))) return false;
	UPhysicsAsset* PA = BodyMesh->GetPhysicsAsset();
	if (!PA || !PA->GetPathName().StartsWith(TEXT("/Game/Monsters/SteleCantor/"))) return false;

	const FReferenceSkeleton& Ref = BodyMesh->GetRefSkeleton();
	TArray<FTransform> Rest = Ref.GetRefBonePose();
	for (int32 i = 0; i < Rest.Num(); ++i)
	{
		if (Ref.GetParentIndex(i) >= 0) Rest[i] *= Rest[Ref.GetParentIndex(i)];
	}

	struct FPart
	{
		FName Bone, End;
		float Radius, Mass;
		float Swing1, Swing2, Twist, OffsetDeg;
	};

	// 18 articulated humanoid bodies scaled to 340 cm stone-martyr proportions (~165 kg heavy marble Lord!).
	// Decorative `yoke_back`, `ring_forearm_r`, fingers, and split skull halves are intentionally excluded from
	// ragdoll floor collision so the corpse NEVER props up in midair on spikes or glitches on uneven flagstones!
	const FPart Parts[] = {
		{ TEXT("pelvis"),     TEXT("spine_01"),    24.f, 28.f,  0.f,  0.f,  0.f,  0.f },
		{ TEXT("spine_01"),   TEXT("spine_02"),    24.f, 18.f, 16.f, 14.f, 12.f,  0.f },
		{ TEXT("spine_02"),   TEXT("spine_03"),    25.f, 20.f, 18.f, 14.f, 12.f,  0.f },
		{ TEXT("spine_03"),   TEXT("neck_01"),     26.f, 22.f, 18.f, 14.f, 12.f,  0.f },
		{ TEXT("neck_01"),    TEXT("head"),        14.f,  5.f, 20.f, 16.f, 14.f,  0.f },
		{ TEXT("head"),       TEXT("head"),        20.f, 12.f, 28.f, 20.f, 24.f,  0.f },
		{ TEXT("upperarm_l"), TEXT("lowerarm_l"),  13.f,  7.f, 70.f, 46.f, 34.f, 26.f },
		{ TEXT("upperarm_r"), TEXT("lowerarm_r"),  13.f,  7.f, 70.f, 46.f, 34.f, 26.f },
		{ TEXT("lowerarm_l"), TEXT("hand_l"),      11.f,  4.5f, 60.f, 12.f, 22.f, 46.f },
		{ TEXT("lowerarm_r"), TEXT("hand_r"),      11.f,  5.5f, 60.f, 12.f, 22.f, 46.f },
		{ TEXT("hand_l"),     TEXT("middle_01_l"),  9.f,  2.2f, 28.f, 20.f, 20.f,  0.f },
		{ TEXT("hand_r"),     TEXT("middle_01_r"),  9.f,  2.2f, 28.f, 20.f, 20.f,  0.f },
		{ TEXT("thigh_l"),    TEXT("calf_l"),      16.f, 14.f, 56.f, 24.f, 18.f, 22.f },
		{ TEXT("thigh_r"),    TEXT("calf_r"),      16.f, 14.f, 56.f, 24.f, 18.f, 22.f },
		{ TEXT("calf_l"),     TEXT("foot_l"),      12.f,  7.5f, 55.f,  8.f, 10.f, 46.f },
		{ TEXT("calf_r"),     TEXT("foot_r"),      12.f,  7.5f, 55.f,  8.f, 10.f, 46.f },
		{ TEXT("foot_l"),     TEXT("ball_l"),       9.f,  3.2f, 25.f, 13.f, 12.f,  0.f },
		{ TEXT("foot_r"),     TEXT("ball_r"),       9.f,  3.2f, 25.f, 13.f, 12.f,  0.f },
	};

	if (Ref.FindBoneIndex(TEXT("root")) < 0) return false;
	for (const FPart& Part : Parts)
	{
		if (Ref.FindBoneIndex(Part.Bone) < 0 || Ref.FindBoneIndex(Part.End) < 0)
		{
			UE_LOG(LogTemp, Error, TEXT("SteleCantorPhysics: missing bone %s or %s"), *Part.Bone.ToString(), *Part.End.ToString());
			return false;
		}
	}

	auto Pos = [&](FName Key) { return Rest[Ref.FindBoneIndex(Key)].GetLocation(); };
	const FVector Up = FVector::UpVector;
	const FVector Front = ((Pos(TEXT("ball_l")) - Pos(TEXT("foot_l"))) + (Pos(TEXT("ball_r")) - Pos(TEXT("foot_r")))).GetSafeNormal2D();
	const FVector Left = (Pos(TEXT("upperarm_l")) - Pos(TEXT("upperarm_r"))).GetSafeNormal2D();

	PA->Modify();
	PA->SkeletalBodySetups.Reset();
	PA->ConstraintSetup.Reset();
	PA->CollisionDisableTable.Reset();

	struct FVolume { FVector Centre, Half; float Radius; };
	TArray<FVolume> Volumes;

	auto AddBody = [&](FName Key, FVector A, FVector B, float Radius, float Mass)
	{
		const FTransform& RefFrame = Rest[Ref.FindBoneIndex(Key)];
		const float Scale = FMath::Max(0.01f, float(RefFrame.GetScale3D().GetAbsMax()));
		USkeletalBodySetup* Setup = NewObject<USkeletalBodySetup>(PA, NAME_None, RF_Transactional);
		Setup->BoneName = Key;
		Setup->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		Setup->PhysicsType = PhysType_Default;
		Setup->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		Setup->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Setup->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
		Setup->DefaultInstance.SetMassOverride(Mass);
		Setup->DefaultInstance.bUseCCD = true;
		Setup->DefaultInstance.SetMaxDepenetrationVelocity(58.f);

		const FVector Dir = (B - A).GetSafeNormal(UE_SMALL_NUMBER, Up);
		const float Length = FMath::Max(1.f, float(FVector::Distance(A, B)) - 2.f * Radius);
		const FVector Mid = 0.5 * (A + B);

		FKSphylElem Shape;
		Shape.Center = RefFrame.InverseTransformPosition(Mid);
		Shape.Rotation = FRotationMatrix::MakeFromZ(RefFrame.InverseTransformVectorNoScale(Dir)).Rotator();
		Shape.Length = Length / Scale;
		Shape.Radius = Radius / Scale;

		if (Key == TEXT("root"))
		{
			Shape.SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Setup->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Setup->bConsiderForBounds = false;
		}

		Setup->AggGeom.SphylElems.Add(Shape);
		Setup->InvalidatePhysicsData();
		Setup->CreatePhysicsMeshes();
		PA->SkeletalBodySetups.Add(Setup);
		Volumes.Add({ Mid, Dir * (Length * 0.5), Radius });
	};

	// Non-colliding helper container root + 18 articulated anatomical bodies
	AddBody(TEXT("root"), Pos(TEXT("root")), Pos(TEXT("root")), 1.f, 1.f);
	for (const FPart& Part : Parts)
	{
		FVector A = Pos(Part.Bone);
		FVector B = Pos(Part.End);
		if (Part.Bone == TEXT("head"))
		{
			A += Front * 2.0;
			B = A + Up * 48.0;
		}
		else if (Part.Bone == TEXT("spine_03"))
		{
			A -= Left * 16.0;
			B = A + Left * 32.0;
		}
		AddBody(Part.Bone, A, B, Part.Radius, Part.Mass);
	}

	PA->UpdateBodySetupIndexMap();

	for (const FPart& Part : Parts)
	{
		const int32 Child = Ref.FindBoneIndex(Part.Bone);
		int32 Parent = Ref.GetParentIndex(Child);
		while (Parent >= 0 && PA->FindBodyIndex(Ref.GetBoneName(Parent)) == INDEX_NONE)
		{
			Parent = Ref.GetParentIndex(Parent);
		}
		if (Parent < 0) return false;
		const FName ParentName = Ref.GetBoneName(Parent);

		FVector Axis = (Pos(Part.End) - Pos(Part.Bone)).GetSafeNormal(UE_SMALL_NUMBER, Up);
		const FString Name = Part.Bone.ToString();
		FVector Bend = Name.StartsWith(TEXT("calf_")) ? -Front : Front;
		if (Name.StartsWith(TEXT("lowerarm_")))
		{
			Bend = Front + Left * (Name.EndsWith(TEXT("_l")) ? -0.48 : 0.48);
		}
		if (FMath::Abs(Axis.Dot(Bend)) > 0.95) Bend = Up;

		const FQuat Q = FRotationMatrix::MakeFromXY(Axis, Bend).ToQuat();
		const FQuat P = (Q * FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(Part.OffsetDeg))).GetNormalized();

		UPhysicsConstraintTemplate* Joint = NewObject<UPhysicsConstraintTemplate>(PA, NAME_None, RF_Transactional);
		FConstraintInstance& C = Joint->DefaultInstance;
		C.JointName = Part.Bone;
		C.ConstraintBone1 = Part.Bone;
		C.ConstraintBone2 = ParentName;
		// Retain local RefFrame + mandatory SetDefaultProfile(C) to prevent 100x scale ragdoll blowup!
		C.SetRefFrame(EConstraintFrame::Frame1, FTransform(Q, Pos(Part.Bone)).GetRelativeTransform(Rest[Child]));
		C.SetRefFrame(EConstraintFrame::Frame2, FTransform(P, Pos(Part.Bone)).GetRelativeTransform(Rest[Parent]));
		C.SetLinearXLimit(LCM_Locked, 0.f);
		C.SetLinearYLimit(LCM_Locked, 0.f);
		C.SetLinearZLimit(LCM_Locked, 0.f);
		C.SetAngularSwing1Limit(Part.Swing1 > 0.f ? ACM_Limited : ACM_Locked, Part.Swing1);
		C.SetAngularSwing2Limit(Part.Swing2 > 0.f ? ACM_Limited : ACM_Locked, Part.Swing2);
		C.SetAngularTwistLimit(Part.Twist > 0.f ? ACM_Limited : ACM_Locked, Part.Twist);
		C.SetDisableCollision(true);
		C.SetProjectionParams(true, 0.25f, 0.22f, 1.8f, 10.f);
		Joint->SetDefaultProfile(C);
		PA->ConstraintSetup.Add(Joint);
		PA->DisableCollision(PA->FindBodyIndex(Part.Bone), PA->FindBodyIndex(ParentName));
	}

	// Disable self-collision between initially touching/adjacent bodies + root
	for (int32 i = 0; i < Volumes.Num(); ++i)
	{
		for (int32 j = i + 1; j < Volumes.Num(); ++j)
		{
			FVector L, R;
			FMath::SegmentDistToSegmentSafe(
				Volumes[i].Centre - Volumes[i].Half, Volumes[i].Centre + Volumes[i].Half,
				Volumes[j].Centre - Volumes[j].Half, Volumes[j].Centre + Volumes[j].Half, L, R);
			if (i == 0 || FVector::Dist(L, R) < Volumes[i].Radius + Volumes[j].Radius + 3.0)
			{
				PA->DisableCollision(i, j);
			}
		}
	}

	PA->UpdateBoundsBodiesArray();
	PA->PreviewSkeletalMesh = BodyMesh;
	PA->MarkPackageDirty();
	BodyMesh->MarkPackageDirty();
	UE_LOG(LogTemp, Display, TEXT("SteleCantorPhysics: authored %d bodies, %d anatomical constraints (Powered Ragdoll V3 ready)"),
		PA->SkeletalBodySetups.Num(), PA->ConstraintSetup.Num());
	return true;
#else
	return false;
#endif
}
