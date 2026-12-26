#include "BelltailTrail.h"
#include "BelltailSerpentLord.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"

FVector FBelltailTrail::Sample(double Distance) const
{
	for (int32 I = 1; I < Path.Num(); ++I)
	{
		const FVector Delta = Path[I] - Path[I-1];
		const double Length = Delta.Size2D();
		if (Length > .01 && Distance <= Length) return Path[I-1] + Delta * (Distance/Length);
		Distance -= Length;
	}
	return Path.Last() + (Path.Last()-Path[Path.Num()-2]).GetSafeNormal2D() * Distance;
}

void FBelltailTrail::Prepare(ABelltailSerpentLord& Snake, float Blend, float Dt)
{
	Weight = 0.f;
	auto* Mesh = Snake.GetMesh();
	if (!Snake.IsSlithering() || !Snake.GetCharacterMovement()->IsMovingOnGround())
	{
		Path.Reset();
		return;
	}
	if (Indices.Num() != Count)
	{
		Indices.Reset();
		for (int32 I = 1; I <= 10; ++I) Indices.Add(Mesh->GetBoneIndex(*FString::Printf(TEXT("abdomen_%02d"), I)));
		for (int32 I = 1; I <= 9; ++I) Indices.Add(Mesh->GetBoneIndex(*FString::Printf(TEXT("tail_%02d"), I)));
		for (FName Bone : {FName(TEXT("tail_hammer_neck")),FName(TEXT("tail_hammer")),FName(TEXT("tail_hammer_tip"))})
			Indices.Add(Mesh->GetBoneIndex(Bone));
		if (Indices.Contains(INDEX_NONE)) { Indices.Reset(); return; }
	}
	const FVector Here = Snake.GetNavAgentLocation();
	const bool bReset = Path.Num() < 2 || FVector::DistSquared(Here,Path[0]) > FMath::Square(140.);
	if (bReset)
	{
		Path.Reset(55);
		for (int32 I = 0; I <= 50; ++I) Path.Add(Here - Snake.GetActorForwardVector() * (12. * I));
		FloorDelay = 0.f;
	}
	else
	{
		if (FVector::Dist2D(Here,Path[1]) > 12.) Path.Insert(Here,0);
		else Path[0] = Here;
		if (Path.Num() > 54) Path.SetNum(54,EAllowShrinking::No);
	}
	const FTransform Frame = Mesh->GetComponentTransform();
	// Arc stations include the separate rigid hammer. Smooth over a body width at corners.
	constexpr double Distance[Count] = {0,30,59,86,114,140,164,189,212,236,262,276,292,308,323,339,354,368,383,397,412,489};
	FVector Stations[Count];
	for (int32 I = 0; I < Count; ++I)
	{
		const double D = Distance[I];
		Stations[I] = (Sample(FMath::Max(0.,D-26.)) + 2.*Sample(D) + Sample(D+26.)) * .25;
		if (I) Directions[I-1] = Frame.InverseTransformVectorNoScale(Stations[I]-Stations[I-1]).GetSafeNormal2D();
	}
	Weight = Blend;
	FloorDelay -= Dt;
	if (FloorDelay > 0.f) return;
	FloorDelay = .08f;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(BelltailBelly),false,&Snake);
	for (int32 I = 3; I < Count; I += 3)
	{
		FHitResult Hit;
		const FVector P = Stations[I];
		double Offset = P.Z-Here.Z;
		if (Snake.GetWorld()->LineTraceSingleByChannel(Hit,P+FVector(0,0,52),P-FVector(0,0,80),ECC_Visibility,Q)
			&& Snake.GetCharacterMovement()->IsWalkable(Hit) && FMath::Abs(Hit.ImpactPoint.Z-P.Z) < 40.)
			Offset = Hit.ImpactPoint.Z-Here.Z;
		Heights[I] = bReset ? Offset : FMath::Lerp(Heights[I],Offset,.65);
		for (int32 J=1; J<3; ++J) Heights[I-3+J] = FMath::Lerp(Heights[I-3], Heights[I], J/3.);
	}
}

void FBelltailTrail::Apply(FComponentSpacePoseContext& Output) const
{
	if (Weight <= 0.f || Indices.Num() != Count) return;
	auto& Pose = Output.Pose;
	const auto& Bones = Pose.GetPose().GetBoneContainer();
	TArray<FCompactPoseBoneIndex,TInlineAllocator<Count>> Keys;
	FTransform Original[Count];
	for (int32 I=0; I<Count; ++I)
	{
		const auto Key = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Indices[I]));
		if (Key.GetInt()==INDEX_NONE) return;
		Keys.Add(Key);
		Original[I] = Pose.GetComponentSpaceTransform(Key);
	}
	FVector Pos = Original[0].GetLocation();
	// In imported mesh space the snake faces +Y. Clamp course changes per link, preserving bone lengths.
	const FVector Back(0,-1,0);
	FVector Course = Back;
	FQuat Rotation = FQuat::Identity;
	for (int32 I=0; I<Count; ++I)
	{
		FTransform Goal = Original[I];
		Goal.SetLocation(Pos);
		if (I+1 < Count)
		{
			const FVector Segment = Original[I+1].GetLocation()-Original[I].GetLocation();
			const double Length = Segment.Size();
			if (Length < .01) return;
			const double Turn = FMath::Atan2((Course ^ Directions[I]).Z, Course | Directions[I]);
			Course = FQuat(FVector::UpVector,FMath::Clamp(Turn,-.32,.32)).RotateVector(Course);
			const double Bend = FMath::Atan2((Back ^ Course).Z, Back | Course);
			const double Z = FMath::Clamp(Original[I+1].GetLocation().Z + Heights[I+1] - Pos.Z,-.8*Length,.8*Length);
			const FVector Step = FQuat(FVector::UpVector,Bend).RotateVector(Segment.GetSafeNormal2D()) *
				FMath::Sqrt(Length*Length-Z*Z) + FVector(0,0,Z);
			Rotation = FQuat::FindBetweenNormals(Segment/Length,Step/Length);
			Pos += Step;
		}
		Goal.SetRotation((Rotation * Original[I].GetRotation()).GetNormalized());
		FTransform Result;
		Result.Blend(Original[I],Goal,Weight);
		Pose.SetComponentSpaceTransform(Keys[I],Result);
	}
}
