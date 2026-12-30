#include "BelltailTrail.h"
#include "BelltailSerpentLord.h"
#include "BelltailV5Contact.h"
#include "Engine/SkeletalMesh.h"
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

void FBelltailTrail::Prepare(ABelltailSerpentLord& Snake, float Dt)
{
	Weight = 0.f;
	PrepareTransition(Snake, Dt);
	auto* Mesh = Snake.GetMesh();
	if (!bValidPose) return;
	if (Indices.Num() != Count)
	{
		Indices.Reset();
		for (int32 I = 1; I <= 10; ++I) Indices.Add(Mesh->GetBoneIndex(*FString::Printf(TEXT("abdomen_%02d"), I)));
		for (int32 I = 1; I <= 9; ++I) Indices.Add(Mesh->GetBoneIndex(*FString::Printf(TEXT("tail_%02d"), I)));
		for (FName Bone : {FName(TEXT("tail_hammer_neck")),FName(TEXT("tail_hammer")),FName(TEXT("tail_hammer_tip"))})
			Indices.Add(Mesh->GetBoneIndex(Bone));
		if (Indices.Contains(INDEX_NONE)) { Indices.Reset(); return; }
		Cervical.Reset(6);
		for (int32 I=1; I<=6; ++I) Cervical.Add(Mesh->GetBoneIndex(*FString::Printf(TEXT("spine_%02d"),I)));
		const auto& Skeleton=Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
		const auto& Bind=Skeleton.GetRefBonePose();
		int32 Bone=Indices[Count-2];
		FTransform Pivot=Bind[Bone];
		while ((Bone=Skeleton.GetParentIndex(Bone))!=INDEX_NONE) Pivot*=Bind[Bone];
		Support.Reset(UE_ARRAY_COUNT(BelltailV5::BronzeSites));
		for (const FVector& Site : BelltailV5::BronzeSites)
			Support.Add(Pivot.InverseTransformPosition(Site));
	}
	using M=EBelltailMove;
	const bool Moving=Move==M::Slither || Move==M::IdleToSlither;
	const bool Grounded=Moving || Move==M::SlitherToIdle || Move==M::Idle || Move==M::FangBite ||
		Move==M::HitReact || Move==M::Pushback || Move==M::IdleToStun || Move==M::Stun ||
		Move==M::Stun_WeakpointOpen || Move==M::StunToIdle;
	// Death disables movement immediately. Keep the last turn underneath the
	// collapsing body until its local pose has taken over, then clear the trail.
	if (!Snake.GetCharacterMovement()->IsMovingOnGround() && Move!=M::Death)
	{
		Path.Reset();
		PathInfluence=0.f;
		return;
	}
	// Pass from course-following to the authored swing and back in clip frames.
	// Use the same accelerated recovery as the player. Leave every live weapon
	// sample unmodified, including both late bites and the secondary drops.
	Weight=Grounded ? 1.f : 1.f-FMath::SmoothStep(.025f,.24f,Age);
	if (Move==M::Awaken)
		Weight=FMath::SmoothStep(111.f,149.f,Age*60.f);
	if (Belltail::IsHeavyStrike(Move) || Move==M::TailDrum || Move==M::SonicShriek)
	{
		const float F=Snake.ClipSeconds(Age)*60.f;
		auto Handoff=[F](float Release,float Return,float Rest)
		{
			return 1.f-FMath::SmoothStep(2.f,Release,F)+FMath::SmoothStep(Return,Rest,F);
		};
		switch (Move)
		{
		case M::CoilLunge: Weight=Handoff(17.f,63.f,90.f); break;
		case M::TailHammerSweep: Weight=Handoff(16.f,73.f,92.f); break;
		case M::TailGroundSlam: Weight=Handoff(21.f,164.f,220.f); break;
		case M::TailDrum: Weight=Handoff(16.f,869.f,899.f); break;
		case M::SonicShriek: Weight=Handoff(20.f,84.f,110.f); break;
		default: break;
		}
	}
	if (Weight<=UE_SMALL_NUMBER)
	{
		Path.Reset();
		PathInfluence=0.f;
		return;
	}
	const FVector Here=Snake.GetNavAgentLocation();
	const FTransform Frame=Mesh->GetComponentTransform();
	const FVector Rear=Frame.TransformVectorNoScale(FVector(0,-1,0)).GetSafeNormal2D();
	const bool bReset=Path.Num()<2 || FVector::DistSquared(Here,Path[0])>FMath::Square(140.);
	if (bReset)
	{
		Path.Reset(64);
		for (int32 I=0; I<=50; ++I) Path.Add(Here+Rear*(12.*I));
		FloorDelay=0.f;
		LastPathAt=Stamp;
	}
	else
	{
		if (FVector::Dist2D(Here,Path[1])>12.) Path.Insert(Here,0);
		else Path[0]=Here;
		if (Path.Num()>62) Path.SetNum(62,EAllowShrinking::No);
	}
	if (Moving && Snake.GetVelocity().SizeSquared2D()>FMath::Square(8.)) LastPathAt=Stamp;
	const bool Track=Moving || (Stamp-LastPathAt<.13);
	PathInfluence=FMath::Lerp(PathInfluence,Track?1.f:0.f,1.f-FMath::Exp(-(Track?9.f:3.7f)*Dt));
	// A long pause retires the old route. Stationary turns use world-space heading
	// springs instead of a synthetic heading change on the full trail at once.
	if (!Track && Stamp-LastPathAt>.98 && PathInfluence<.045f)
	{
		Path.SetNum(2,EAllowShrinking::No);
		Path[0]=Here;
		Path[1]=Here+Rear*12.;
	}
	constexpr double Distance[Count]={0,33.56,67.12,97.14,127.17,157.19,183.68,211.94,238.44,264.93,294.96,
		310.88,328.55,346.23,363.01,380.67,398.33,413.34,430.13,446.03,462.83,546.02};
	FVector Stations[Count];
	const int32 Steps=FMath::Clamp(FMath::CeilToInt(Dt*120.f),1,12);
	const double H=FMath::Clamp(double(Dt),0.,.1)/Steps;
	for (int32 I=0;I<Count;++I)
	{
		const double D=Distance[I];
		Stations[I]=(Sample(FMath::Max(0.,D-33.))+2.*Sample(D)+Sample(D+33.))*.25;
		if (I==0) continue;
		const double U=double(I-1)/(Count-2);
		const FVector PathDir=(Stations[I]-Stations[I-1]).GetSafeNormal2D(UE_SMALL_NUMBER,Rear);
		const double Arc=FMath::Atan2((Rear^PathDir).Z,Rear|PathDir);
		const double Aim=FMath::Clamp(Arc,-1.75,1.75)*PathInfluence;
		const FVector Goal=FQuat(FVector::UpVector,Aim).RotateVector(Rear);
		FVector& Current=Directions[I-1];
		double& Speed=Steering[I-1];
		if (bReset || Current.IsNearlyZero())
		{
			Current=Goal;
			Speed=0.;
		}
		// Increasing damping time towards the rigid casting gives it a delayed
		// catch-up on reversal. All substeps are local calculations, no traces.
		const double Omega=FMath::Lerp(36.,9.5,U);
		for (int32 Step=0;Step<Steps;++Step)
		{
			const double Gap=FMath::Atan2((Current^Goal).Z,Current|Goal);
			Speed+=H*(Omega*Omega*Gap-1.84*Omega*Speed);
			Speed=FMath::Clamp(Speed,-7.,7.);
			Current=FQuat(FVector::UpVector,H*Speed).RotateVector(Current);
		}
		const double Limit=FMath::Lerp(.22,1.93,FMath::SmoothStep(-.05,.82,U));
		const double Desired=FMath::Atan2((Rear^Current).Z,Rear|Current);
		Bend[I-1]=FMath::Clamp(Desired,-Limit,Limit);
	}
	FloorDelay-=Dt;
	if (FloorDelay<=0.f)
	{
		FloorDelay=Moving?.066f:.095f;
		FCollisionQueryParams Query(SCENE_QUERY_STAT(BelltailBelly),false,&Snake);
		double SupportZ=Here.Z;
		// Probe the actual previous swing, including lateral travel, and walk
		// the floor vertically along the curve. Reject vertical pillars.
		for (int32 I=3;I<Count;I+=3)
		{
			FVector P=Stations[I];
			if (!bReset && EvaluatedAt>=0.)
			{
				const FVector Prior=Mesh->GetBoneTransform(Indices[I]).GetLocation();
				if (FVector::DistSquared2D(Prior,Here)<FMath::Square(Distance[I]+155.)) P=Prior;
			}
			P.Z=SupportZ;
			FHitResult Hit;
			if (Snake.GetWorld()->LineTraceSingleByChannel(Hit,P+FVector(0,0,55),P-FVector(0,0,82),ECC_Visibility,Query) &&
				Snake.GetCharacterMovement()->IsWalkable(Hit) && FMath::Abs(Hit.ImpactPoint.Z-SupportZ)<45.)
				SupportZ=Hit.ImpactPoint.Z;
			Ground[I]=SupportZ-Here.Z;
			for (int32 J=1;J<3;++J) Ground[I-3+J]=FMath::Lerp(Ground[I-3],Ground[I],J/3.);
		}
	}
	for (int32 I=1;I<Count;++I)
		Heights[I]=bReset ? Ground[I] : FMath::Lerp(Heights[I],Ground[I],1.-FMath::Exp(-Dt*18.));
}

void FBelltailTrail::ApplyPath(FComponentSpacePoseContext& Output) const
{
	if (Weight<=0.f || Indices.Num()!=Count) return;
	auto& Pose=Output.Pose;
	const auto& Bones=Pose.GetPose().GetBoneContainer();
	TArray<FCompactPoseBoneIndex,TInlineAllocator<Count>> Keys;
	FTransform Original[Count];
	for (int32 I=0;I<Count;++I)
	{
		const auto Key=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Indices[I]));
		if (Key.GetInt()==INDEX_NONE) return;
		Keys.Add(Key);
		Original[I]=Pose.GetComponentSpaceTransform(Key);
	}

	// Correct the support of the complete mixed pose, not the unblended clip.
	// The rigid last link (20 -> 21) keeps its authored pitch and roll.
	constexpr int32 Hammer=Count-2;
	double Clearance=1.e6;
	for (const FVector& Site : Support)
		Clearance=FMath::Min(Clearance,Original[Hammer].TransformPosition(Site).Z);
	const double Floor=FMath::Max(Heights[Hammer],Heights[Count-1]);
	const double Lift=FMath::Clamp(.74-Clearance,0.,27.);
	FVector Position=Original[0].GetLocation();
	double LastAngle=0.;
	FQuat Rotation=FQuat::Identity;
	for (int32 I=0;I<Count;++I)
	{
		FTransform Goal=Original[I];
		Goal.SetLocation(Position);
		if (I+1<Count)
		{
			const FVector Segment=Original[I+1].GetLocation()-Original[I].GetLocation();
			const double Length=Segment.Size();
			if (Length<.01) return;
			const double Turn=FMath::Clamp(Bend[I]-LastAngle,-.21,.21);
			LastAngle+=Turn;
			const FQuat Yaw(FVector::UpVector,LastAngle*Weight);
			const double U=FMath::SmoothStep(10.,double(Hammer),double(I+1));
			const double Dz=FMath::Lerp(Heights[I+1],Floor+Lift,U)*Weight;
			// Only the course may rotate the hammer, never shorten or stretch it.
			const double Z=I==Hammer ? Segment.Z :
				FMath::Clamp(Original[I+1].GetLocation().Z+Dz-Position.Z,-.995*Length,.995*Length);
			const FVector Flat=Yaw.RotateVector(Segment.GetSafeNormal2D(UE_SMALL_NUMBER,FVector(0,-1,0)));
			const FVector Step=Flat*FMath::Sqrt(FMath::Max(0.,Length*Length-Z*Z))+FVector(0,0,Z);
			Rotation=I==Hammer ? Yaw : FQuat::FindBetweenNormals(Segment/Length,Step/Length);
			Position+=Step;
		}
		Goal.SetRotation((Rotation*Original[I].GetRotation()).GetNormalized());
		Pose.SetComponentSpaceTransform(Keys[I],Goal);
	}
}
