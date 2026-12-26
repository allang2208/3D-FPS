#include "BelltailSerpentLord.h"
#include "Engine/SkeletalMesh.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

bool ABelltailSerpentLord::PrepareBelltailPhysics(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
	if (!InMesh || !InMesh->GetPhysicsAsset() ||
		!InMesh->GetPathName().StartsWith(TEXT("/Game/Monsters/BelltailSerpent/SK_BelltailSerpent."))) return false;
	auto* Asset = InMesh->GetPhysicsAsset();
	const auto& Ref = InMesh->GetRefSkeleton();
	TArray<FTransform> Rest = Ref.GetRefBonePose();
	for (int32 I = 1; I < Rest.Num(); ++I) Rest[I] *= Rest[Ref.GetParentIndex(I)];
	TArray<FName> Front, Rear;
	for (int32 I = 1; I <= 6; ++I) Front.Add(FName(*FString::Printf(TEXT("spine_%02d"), I)));
	Front.Add(TEXT("neck_collar"));
	Front.Add(TEXT("head"));
	for (int32 I = 1; I <= 10; ++I) Rear.Add(FName(*FString::Printf(TEXT("abdomen_%02d"), I)));
	for (int32 I = 1; I <= 9; ++I) Rear.Add(FName(*FString::Printf(TEXT("tail_%02d"), I)));
	Rear.Append({TEXT("tail_hammer_neck"), TEXT("tail_hammer"), TEXT("tail_hammer_tip")});
	TArray<FName> Required = Front;
	Required.Append(Rear);
	Required.Append({TEXT("throat_core"), TEXT("jaw")});
	for (FName Bone : Required)
	{
		if (Ref.FindBoneIndex(Bone) == INDEX_NONE)
		{
			UE_LOG(LogTemp, Error, TEXT("Belltail physics: missing %s"), *Bone.ToString());
			return false;
		}
	}
	// Query shapes only. The continuous corpse proxy has its own binding and no live joints.
	Asset->Modify();
	Asset->SkeletalBodySetups.Reset();
	Asset->ConstraintSetup.Reset();
	Asset->CollisionDisableTable.Reset();
	auto Position = [&](FName Name) { return Rest[Ref.FindBoneIndex(Name)].GetLocation(); };
	auto AddBody = [&](FName Name, FVector A, FVector B, float Radius)
	{
		const FTransform& Bone = Rest[Ref.FindBoneIndex(Name)];
		auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = Name;
		Body->bConsiderForBounds = true;
		const FVector Start = Bone.InverseTransformPosition(A);
		const FVector End = Bone.InverseTransformPosition(B);
		Radius /= FMath::Max(.01f, float(Bone.GetScale3D().GetAbsMax()));
		if (Start.Equals(End))
		{
			FKSphereElem Sphere;
			Sphere.Center = Start;
			Sphere.Radius = Radius;
			Body->AggGeom.SphereElems.Add(Sphere);
		}
		else
		{
			FKSphylElem Cap;
			Cap.Center = .5 * (Start+End);
			Cap.Rotation = FRotationMatrix::MakeFromZ(End-Start).Rotator();
			Cap.Length = FMath::Max(2.f, float((End-Start).Size()) - Radius * .85f);
			Cap.Radius = Radius;
			Body->AggGeom.SphylElems.Add(Cap);
		}
		Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		Body->PhysicsType = PhysType_Kinematic;
		Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
		Body->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Body->InvalidatePhysicsData();
		Body->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(Body);
	};
	for (int32 I = 0; I+1 < Front.Num(); ++I)
		AddBody(Front[I], Position(Front[I]), Position(Front[I+1]), I == 6 ? 32.f : 29.f);
	for (int32 I = 0; I+1 < Rear.Num(); ++I)
	{
		const float Radius = I == 20 ? 34.f : (I >= 10 ? 18.f : 28.f - I * .6f);
		AddBody(Rear[I], Position(Rear[I]), Position(Rear[I+1]), Radius);
	}
	const FVector Throat = Position(TEXT("throat_core"));
	const FVector Jaw = Position(TEXT("jaw"));
	const FVector NoseAxis = (Throat - Position(TEXT("head"))).GetSafeNormal();
	AddBody(TEXT("head"), Position(TEXT("head")) + FVector(0,0,10), Throat + NoseAxis * 43. + FVector(0,0,12), 24.f);
	AddBody(TEXT("jaw"), Jaw, Jaw + NoseAxis * 58. - FVector(0,0,15), 14.f);
	AddBody(TEXT("throat_core"), Throat, Throat, 18.f);
	Asset->UpdateBodySetupIndexMap();
	Asset->UpdateBoundsBodiesArray();
	Asset->PostEditChange();
	Asset->MarkPackageDirty();
	UE_LOG(LogTemp, Display, TEXT("Belltail: authored %d query bodies"), Asset->SkeletalBodySetups.Num());
	return true;
#else
	return false;
#endif
}
